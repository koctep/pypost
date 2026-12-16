"""Git operations service for collection libraries (PYPOST-1222).

Manages repository lifecycle operations including clone, fetch, pull, status,
branch management, working tree dirty guards, and manifest discovery.
"""
from __future__ import annotations

import logging
import os
import shutil
import signal
import subprocess
import sys
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Optional
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from pypost.core.cancellation import CancellationToken, OperationCancelledError
from pypost.core.execution_context import ensure_execution_context, execution_id_or_dash
from pypost.core.git_auth import GitAuthEnvironmentManager, transient_git_auth_env
from pypost.core.library_manifest import MANIFEST_CANDIDATE_NAMES
from pypost.models.git_library import (
    GitAuthConfig,
    GitBranchInfo,
    GitDiagnosticError,
    GitDiagnosticErrorCode,
    GitOperationResult,
    GitOperationType,
    GitRepoStatus,
)

logger = logging.getLogger(__name__)

__all__ = ["GitLibraryService", "sanitize_git_url"]


def sanitize_git_url(url: str) -> str:
    """Mask embedded credentials in git remote URL for safe logging and diagnostics.

    Args:
        url: Raw Git remote URL.

    Returns:
        str: Sanitized URL with username/password masked.
    """
    if not url:
        return ""
    try:
        parts = urlsplit(url)
        netloc = parts.netloc
        if parts.username or parts.password:
            if "@" in netloc:
                _, host = netloc.rsplit("@", 1)
                netloc = f"***:***@{host}"
        sensitive = {
            "access_token",
            "api_key",
            "auth",
            "key",
            "password",
            "passphrase",
            "secret",
            "token",
        }
        query = urlencode(
            [
                (key, "***" if key.casefold() in sensitive else value)
                for key, value in parse_qsl(parts.query, keep_blank_values=True)
            ]
        )
        fragment = "***" if parts.fragment else ""
        return urlunsplit((parts.scheme, netloc, parts.path, query, fragment))
    except Exception:
        pass
    return url


class GitLibraryService:
    """Service providing Git repository lifecycle management and safety guards."""

    def __init__(
        self,
        base_dir: Optional[Path | str] = None,
        git_binary: str = "git",
        default_timeout: float = 30.0,
    ) -> None:
        """Initialize GitLibraryService.

        Args:
            base_dir: Directory where cloned libraries reside. Defaults to ~/.pypost/libraries.
            git_binary: Path or command name for git executable.
            default_timeout: Default timeout in seconds for network Git operations.
        """
        if base_dir is not None:
            self.base_dir = Path(base_dir).expanduser().resolve()
        else:
            self.base_dir = (Path.home() / ".pypost" / "libraries").resolve()

        self.git_binary = git_binary
        self.default_timeout = default_timeout
        self.auth_manager = GitAuthEnvironmentManager()

    def get_library_dir(self, library_id: str) -> Path:
        """Get the filesystem path for a specific collection library repository."""
        if (
            not library_id.strip()
            or library_id in {".", ".."}
            or "/" in library_id
            or "\\" in library_id
        ):
            raise ValueError("Library ID must be a single non-empty path component.")
        candidate = (self.base_dir / library_id).resolve(strict=False)
        try:
            candidate.relative_to(self.base_dir)
        except ValueError as error:
            raise ValueError("Library ID must resolve inside the managed library root.") from error
        return candidate

    def is_git_installed(self) -> bool:
        """Check whether git executable is available on system PATH."""
        return shutil.which(self.git_binary) is not None

    def _terminate_process_tree(
        self,
        proc: subprocess.Popen[str],
        grace_s: float = 0.5,
        execution_id: Optional[str] = None,
    ) -> None:
        """Terminate a spawned git process and its entire child process tree."""
        if proc.poll() is not None:
            return
        eid = execution_id_or_dash(execution_id)

        if sys.platform != "win32":
            def _soft_kill() -> None:
                os.killpg(proc.pid, signal.SIGTERM)

            def _hard_kill() -> None:
                os.killpg(proc.pid, signal.SIGKILL)

            soft_kill: Callable[[], None] = _soft_kill
            hard_kill: Callable[[], None] = _hard_kill
        else:
            soft_kill = proc.terminate
            hard_kill = proc.kill

        for action, should_wait in ((soft_kill, True), (hard_kill, False)):
            try:
                action()
            except OSError:
                pass
            if should_wait:
                try:
                    proc.wait(timeout=grace_s)
                    logger.debug(
                        "git_process_tree_terminated pid=%s escalated=%s execution_id=%s",
                        proc.pid,
                        False,
                        eid,
                    )
                    return
                except subprocess.TimeoutExpired:
                    logger.warning(
                        "git_process_tree_kill_escalated pid=%s grace_s=%s execution_id=%s",
                        proc.pid,
                        grace_s,
                        eid,
                    )
            else:
                logger.debug(
                    "git_process_tree_terminated pid=%s escalated=%s execution_id=%s",
                    proc.pid,
                    True,
                    eid,
                )

    def _run_git(
        self,
        args: list[str],
        cwd: Optional[Path] = None,
        auth: Optional[GitAuthConfig] = None,
        timeout: Optional[float] = None,
        cancellation_token: Optional[CancellationToken] = None,
    ) -> tuple[int, str, str]:
        """Execute a git command within an isolated environment.

        Args:
            args: Command line arguments to pass to git.
            cwd: Working directory for command execution.
            auth: Optional GitAuthConfig for transient credential injection.
            timeout: Timeout in seconds.
            cancellation_token: Optional token to abort the git process tree mid-flight.

        Returns:
            tuple[int, str, str]: (returncode, stdout, stderr)

        Raises:
            GitDiagnosticError: If git executable is missing or operation times out.
            OperationCancelledError: If cancellation_token is cancelled before or during execution.
        """
        if cancellation_token is not None:
            cancellation_token.throw_if_cancellation_requested()

        t = timeout if timeout is not None else self.default_timeout
        cmd = [self.git_binary] + args
        subcommand = args[0] if args else "unknown"
        eid = execution_id_or_dash()
        start_new_session = sys.platform != "win32"
        creationflags = (
            getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
            if sys.platform == "win32"
            else 0
        )

        with transient_git_auth_env(auth) as env:
            try:
                proc = subprocess.Popen(
                    cmd,
                    cwd=cwd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    errors="replace",
                    env=env,
                    start_new_session=start_new_session,
                    creationflags=creationflags,
                )
            except FileNotFoundError as exc:
                logger.error(
                    "git_binary_not_found binary=%s error=%s execution_id=%s",
                    self.git_binary,
                    exc,
                    eid,
                )
                raise GitDiagnosticError(
                    code=GitDiagnosticErrorCode.GIT_NOT_INSTALLED,
                    message=f"Git executable '{self.git_binary}' not found on system PATH",
                    repo_path=cwd,
                ) from exc

            logger.debug(
                "git_subprocess_spawned subcommand=%s pid=%s execution_id=%s",
                subcommand,
                proc.pid,
                eid,
            )

            proc_lock = threading.Lock()
            proc_done = False
            cancelled_flag = threading.Event()
            unregister: Optional[Callable[[], None]] = None

            if cancellation_token is not None:

                def _on_cancel() -> None:
                    cancelled_flag.set()
                    with proc_lock:
                        if proc_done:
                            return
                        self._terminate_process_tree(proc, execution_id=eid)

                unregister = cancellation_token.register_callback(_on_cancel)

            def _raise_if_cancelled(cause: Optional[BaseException] = None) -> None:
                if cancelled_flag.is_set() or (
                    cancellation_token is not None and cancellation_token.is_cancellation_requested
                ):
                    reason = (
                        cancellation_token.cancellation_reason
                        if cancellation_token is not None
                        else None
                    )
                    logger.info("git_command_cancelled subcommand=%s", subcommand)
                    err = OperationCancelledError(reason or "Git operation was cancelled.")
                    if cause is not None:
                        raise err from cause
                    raise err

            try:
                stdout, stderr = proc.communicate(timeout=t)
            except subprocess.TimeoutExpired as exc:
                with proc_lock:
                    if not proc_done:
                        self._terminate_process_tree(proc, execution_id=eid)
                try:
                    proc.communicate(timeout=1.0)
                except Exception:
                    pass
                _raise_if_cancelled(exc)
                logger.error("git_command_timeout subcommand=%s timeout=%s", subcommand, t)
                raise GitDiagnosticError(
                    code=GitDiagnosticErrorCode.TIMEOUT,
                    message=f"Git command '{' '.join(args)}' timed out after {t}s",
                    repo_path=cwd,
                ) from exc
            finally:
                with proc_lock:
                    proc_done = True
                if unregister is not None:
                    unregister()

            _raise_if_cancelled()

            return proc.returncode, stdout, stderr

    def _classify_git_error(
        self,
        stderr: str,
        stdout: str,
        default_code: GitDiagnosticErrorCode = GitDiagnosticErrorCode.COMMAND_FAILED,
    ) -> GitDiagnosticErrorCode:
        """Classify git failure output into a structured diagnostic error code."""
        combined = f"{stdout}\n{stderr}".lower()
        if (
            "authentication failed" in combined
            or "permission denied (publickey)" in combined
            or "fatal: could not read username" in combined
            or "could not read password" in combined
            or "invalid username or password" in combined
        ):
            return GitDiagnosticErrorCode.AUTH_FAILED

        if (
            "repository not found" in combined
            or "remote error" in combined
            or "could not resolve host" in combined
            or "does not exist" in combined
            or "not found" in combined
        ):
            return GitDiagnosticErrorCode.REPO_NOT_FOUND

        if (
            "remote branch" in combined
            or "pathspec" in combined
            or "did not match any file" in combined
        ):
            return GitDiagnosticErrorCode.BRANCH_NOT_FOUND

        if (
            "automatic merge failed" in combined
            or "fix conflicts" in combined
            or "merge conflict" in combined
        ):
            return GitDiagnosticErrorCode.MERGE_CONFLICT

        if (
            "would be overwritten by merge" in combined
            or "your local changes to the following files would be overwritten" in combined
        ):
            return GitDiagnosticErrorCode.DIRTY_WORKING_TREE

        return default_code

    def check_dirty(
        self, library_id: str, repo_path: Optional[Path | str] = None
    ) -> tuple[bool, list[str]]:
        """Check whether repository working tree has uncommitted or untracked modifications.

        Args:
            library_id: Collection library identifier.

        Returns:
            tuple[bool, list[str]]: (is_dirty, list of modified/untracked file paths)
        """
        with ensure_execution_context():
            logger.debug(
                "git_check_dirty_started library_id=%s execution_id=%s",
                library_id,
                execution_id_or_dash(),
            )
            repo_dir = (
                Path(repo_path) if repo_path is not None else self.get_library_dir(library_id)
            )
            if not repo_dir.exists() or not (repo_dir / ".git").exists():
                logger.debug(
                    "git_check_dirty_skipped_no_repo library_id=%s execution_id=%s",
                    library_id,
                    execution_id_or_dash(),
                )
                return False, []

            ret, stdout, stderr = self._run_git(
                ["status", "--porcelain=v1", "-uall"],
                cwd=repo_dir,
                timeout=5.0,
            )
            if ret != 0:
                logger.warning("git_status_check_failed repo=%s stderr=%s", repo_dir, stderr)
                return True, ["<status_check_failed>"]

            dirty_files: list[str] = []
            for line in stdout.splitlines():
                line = line.rstrip()
                if not line:
                    continue
                # First 2 chars are status codes, 3rd is space, 4th onwards is filepath
                filepath = line[3:].strip()
                if filepath:
                    dirty_files.append(filepath)

            is_dirty = len(dirty_files) > 0
            if is_dirty:
                logger.debug(
                    "git_dirty_tree_detected library_id=%s count=%d files=%s execution_id=%s",
                    library_id,
                    len(dirty_files),
                    dirty_files,
                    execution_id_or_dash(),
                )
            else:
                logger.debug(
                    "git_dirty_tree_clean library_id=%s execution_id=%s",
                    library_id,
                    execution_id_or_dash(),
                )
            return is_dirty, dirty_files

    def discover_manifest(self, library_id: str) -> Optional[Path]:
        """Auto-discover library manifest file in the cloned repository root."""
        with ensure_execution_context():
            logger.debug(
                "git_manifest_discovery_started library_id=%s execution_id=%s",
                library_id,
                execution_id_or_dash(),
            )
            repo_dir = self.get_library_dir(library_id)
            if not repo_dir.exists():
                logger.debug(
                    "git_manifest_not_found library_id=%s reason=no_repo_dir execution_id=%s",
                    library_id,
                    execution_id_or_dash(),
                )
                return None

            for name in MANIFEST_CANDIDATE_NAMES:
                candidate = repo_dir / name
                if candidate.is_file():
                    logger.debug(
                        "git_manifest_discovered library_id=%s path=%s execution_id=%s",
                        library_id,
                        candidate,
                        execution_id_or_dash(),
                    )
                    return candidate
            logger.debug(
                "git_manifest_not_found library_id=%s execution_id=%s",
                library_id,
                execution_id_or_dash(),
            )
            return None

    def clone(
        self,
        url: str,
        library_id: str,
        branch: Optional[str] = None,
        auth: Optional[GitAuthConfig] = None,
        force: bool = False,
        timeout: Optional[float] = None,
        cancellation_token: Optional[CancellationToken] = None,
    ) -> GitOperationResult:
        """Clone a remote repository into the library storage directory.

        Args:
            url: Remote repository URL.
            library_id: Unique library identifier.
            branch: Optional initial branch to checkout.
            auth: Optional authentication configuration.
            force: If True, overwrite existing destination directory.
            timeout: Optional operation timeout in seconds.
            cancellation_token: Optional token to cancel the clone mid-flight.

        Returns:
            GitOperationResult: Structured operation result.

        Raises:
            GitDiagnosticError: If destination is not empty, clone fails, or auth fails.
            OperationCancelledError: If cancelled via cancellation_token.
        """
        with ensure_execution_context():
            if cancellation_token is not None:
                cancellation_token.throw_if_cancellation_requested()

            dest_dir = self.get_library_dir(library_id)
            sanitized_url = sanitize_git_url(url)
            logger.info(
                "git_clone_started library_id=%s url=%s branch=%s force=%s execution_id=%s",
                library_id,
                sanitized_url,
                branch,
                force,
                execution_id_or_dash(),
            )

            if dest_dir.exists() and any(dest_dir.iterdir()):
                if not force:
                    logger.warning(
                        "git_clone_destination_not_empty path=%s execution_id=%s",
                        dest_dir,
                        execution_id_or_dash(),
                    )
                    raise GitDiagnosticError(
                        code=GitDiagnosticErrorCode.DESTINATION_NOT_EMPTY,
                        message=(
                            f"Destination directory '{dest_dir}' already exists and is not empty"
                        ),
                        repo_path=dest_dir,
                    )
                logger.info(
                    "git_clone_force_clearing_destination path=%s execution_id=%s",
                    dest_dir,
                    execution_id_or_dash(),
                )
                shutil.rmtree(dest_dir, ignore_errors=True)

            dest_dir.parent.mkdir(parents=True, exist_ok=True)

            args = ["clone", url, str(dest_dir)]
            if branch:
                args.extend(["-b", branch])

            try:
                ret, stdout, stderr = self._run_git(
                    args,
                    cwd=None,
                    auth=auth,
                    timeout=timeout or self.default_timeout,
                    cancellation_token=cancellation_token,
                )
            except OperationCancelledError:
                cleaned_up = dest_dir.exists()
                if cleaned_up:
                    shutil.rmtree(dest_dir, ignore_errors=True)
                logger.info(
                    "git_clone_cancelled library_id=%s path=%s cleaned_up=%s",
                    library_id,
                    dest_dir,
                    cleaned_up,
                )
                raise

            if ret != 0:
                # Clean up destination directory if clone failed partially
                if dest_dir.exists() and not any(dest_dir.iterdir()):
                    shutil.rmtree(dest_dir, ignore_errors=True)

                err_code = self._classify_git_error(
                    stderr, stdout, default_code=GitDiagnosticErrorCode.COMMAND_FAILED
                )
                logger.error(
                    "git_clone_failed url=%s code=%s stderr=%s",
                    sanitized_url,
                    err_code,
                    stderr,
                )
                raise GitDiagnosticError(
                    code=err_code,
                    message=f"Git clone failed: {stderr.strip() or stdout.strip()}",
                    repo_path=dest_dir,
                    details={"stdout": stdout, "stderr": stderr, "url": sanitized_url},
                )

            manifest_path = self.discover_manifest(library_id)
            logger.info(
                "git_clone_success library_id=%s path=%s manifest=%s execution_id=%s",
                library_id,
                dest_dir,
                manifest_path,
                execution_id_or_dash(),
            )

            return GitOperationResult(
                success=True,
                operation=GitOperationType.CLONE,
                library_id=library_id,
                repo_path=dest_dir,
                output=stdout + stderr,
                manifest_path=manifest_path,
            )

    def fetch(
        self,
        library_id: str,
        remote: str = "origin",
        auth: Optional[GitAuthConfig] = None,
        timeout: Optional[float] = None,
    ) -> GitOperationResult:
        """Fetch references from remote repository.

        Args:
            library_id: Collection library identifier.
            remote: Remote name (default 'origin').
            auth: Optional authentication configuration.
            timeout: Optional operation timeout in seconds.

        Returns:
            GitOperationResult: Structured operation result.

        Raises:
            GitDiagnosticError: If fetch fails.
        """
        with ensure_execution_context():
            logger.info(
                "git_fetch_started library_id=%s remote=%s execution_id=%s",
                library_id,
                remote,
                execution_id_or_dash(),
            )
            repo_dir = self.get_library_dir(library_id)
            ret, stdout, stderr = self._run_git(
                ["fetch", remote],
                cwd=repo_dir,
                auth=auth,
                timeout=timeout or self.default_timeout,
            )

            if ret != 0:
                err_code = self._classify_git_error(stderr, stdout)
                logger.error(
                    "git_fetch_failed library_id=%s code=%s stderr=%s",
                    library_id,
                    err_code,
                    stderr,
                )
                raise GitDiagnosticError(
                    code=err_code,
                    message=f"Git fetch failed: {stderr.strip() or stdout.strip()}",
                    repo_path=repo_dir,
                    details={"stdout": stdout, "stderr": stderr},
                )

            logger.info(
                "git_fetch_success library_id=%s remote=%s execution_id=%s",
                library_id,
                remote,
                execution_id_or_dash(),
            )
            return GitOperationResult(
                success=True,
                operation=GitOperationType.FETCH,
                library_id=library_id,
                repo_path=repo_dir,
                output=stdout + stderr,
            )

    def pull(
        self,
        library_id: str,
        remote: str = "origin",
        branch: Optional[str] = None,
        auth: Optional[GitAuthConfig] = None,
        force: bool = False,
        timeout: Optional[float] = None,
        repo_path: Optional[Path | str] = None,
    ) -> GitOperationResult:
        """Pull updates from remote repository with dirty check guard.

        Args:
            library_id: Collection library identifier.
            remote: Remote name (default 'origin').
            branch: Optional branch name to pull.
            auth: Optional authentication configuration.
            force: If True, bypasses dirty tree safety guard.
            timeout: Optional operation timeout in seconds.

        Returns:
            GitOperationResult: Structured operation result.

        Raises:
            GitDiagnosticError: If working tree is dirty or pull fails.
        """
        with ensure_execution_context():
            logger.info(
                "git_pull_started library_id=%s remote=%s branch=%s force=%s execution_id=%s",
                library_id,
                remote,
                branch,
                force,
                execution_id_or_dash(),
            )
            repo_dir = (
                Path(repo_path) if repo_path is not None else self.get_library_dir(library_id)
            )

            # Pre-pull dirty check guard
            if not force:
                is_dirty, dirty_files = self.check_dirty(library_id, repo_path=repo_path)
                if is_dirty:
                    logger.warning(
                        "git_pull_blocked_dirty_tree library_id=%s files=%s execution_id=%s",
                        library_id,
                        dirty_files,
                        execution_id_or_dash(),
                    )
                    raise GitDiagnosticError(
                        code=GitDiagnosticErrorCode.DIRTY_WORKING_TREE,
                        message="Cannot pull updates into a dirty working tree",
                        repo_path=repo_dir,
                        details={"dirty_files": dirty_files},
                    )

            args = ["pull", remote]
            if branch:
                args.append(branch)

            ret, stdout, stderr = self._run_git(
                args,
                cwd=repo_dir,
                auth=auth,
                timeout=timeout or self.default_timeout,
            )

            if ret != 0:
                err_code = self._classify_git_error(stderr, stdout)
                logger.error(
                    "git_pull_failed library_id=%s code=%s stderr=%s",
                    library_id,
                    err_code,
                    stderr,
                )
                raise GitDiagnosticError(
                    code=err_code,
                    message=f"Git pull failed: {stderr.strip() or stdout.strip()}",
                    repo_path=repo_dir,
                    details={"stdout": stdout, "stderr": stderr},
                )

            logger.info(
                "git_pull_success library_id=%s remote=%s execution_id=%s",
                library_id,
                remote,
                execution_id_or_dash(),
            )
            return GitOperationResult(
                success=True,
                operation=GitOperationType.PULL,
                library_id=library_id,
                repo_path=repo_dir,
                output=stdout + stderr,
            )

    def status(
        self,
        library_id: str,
        timeout: Optional[float] = None,
        repo_path: Optional[Path | str] = None,
    ) -> GitRepoStatus:
        """Inspect repository status, active branch, commit details, and sync state.

        Args:
            library_id: Collection library identifier.
            timeout: Optional operation timeout in seconds.

        Returns:
            GitRepoStatus: Snapshot of repository status.
        """
        with ensure_execution_context():
            logger.debug(
                "git_status_started library_id=%s execution_id=%s",
                library_id,
                execution_id_or_dash(),
            )
            repo_dir = (
                Path(repo_path) if repo_path is not None else self.get_library_dir(library_id)
            )

            # Get current branch
            _, stdout_br, _ = self._run_git(
                ["branch", "--show-current"], cwd=repo_dir, timeout=5.0
            )
            current_branch = stdout_br.strip() or None

            # Get latest commit hash
            _, stdout_hash, _ = self._run_git(
                ["rev-parse", "HEAD"], cwd=repo_dir, timeout=5.0
            )
            commit_hash = stdout_hash.strip() or None

            # Get latest commit message
            _, stdout_msg, _ = self._run_git(
                ["log", "-1", "--pretty=format:%s"], cwd=repo_dir, timeout=5.0
            )
            commit_message = stdout_msg.strip() or None

            # Get upstream tracking branch
            ret_track, stdout_track, _ = self._run_git(
                ["rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}"],
                cwd=repo_dir,
                timeout=5.0,
            )
            tracking_branch = (
                stdout_track.strip() if ret_track == 0 and stdout_track.strip() else None
            )

            remote_configured, remote_reachable, remote_url = self._remote_health(
                repo_dir, tracking_branch
            )

            # Calculate ahead/behind counts
            ahead_count = 0
            behind_count = 0
            if tracking_branch:
                ret_cnt, stdout_cnt, _ = self._run_git(
                    ["rev-list", "--left-right", "--count", "HEAD...@{u}"],
                    cwd=repo_dir,
                    timeout=5.0,
                )
                if ret_cnt == 0 and stdout_cnt.strip():
                    parts = stdout_cnt.strip().split()
                    if len(parts) >= 2:
                        try:
                            ahead_count = int(parts[0])
                            behind_count = int(parts[1])
                        except ValueError:
                            pass

            # Dirty & untracked status
            _, stdout_status, _ = self._run_git(
                ["status", "--porcelain=v1", "-uall"],
                cwd=repo_dir,
                timeout=5.0,
            )
            dirty_files: list[str] = []
            untracked_files: list[str] = []
            for line in stdout_status.splitlines():
                line = line.rstrip()
                if not line:
                    continue
                prefix = line[:2]
                filepath = line[3:].strip()
                if prefix == "??":
                    untracked_files.append(filepath)
                    dirty_files.append(filepath)
                elif filepath:
                    dirty_files.append(filepath)

            is_clean = len(dirty_files) == 0

            logger.debug(
                "git_status_completed library_id=%s branch=%s clean=%s "
                "ahead=%d behind=%d dirty_count=%d untracked_count=%d execution_id=%s",
                library_id,
                current_branch,
                is_clean,
                ahead_count,
                behind_count,
                len(dirty_files),
                len(untracked_files),
                execution_id_or_dash(),
            )

            return GitRepoStatus(
                library_id=library_id,
                repo_path=repo_dir,
                current_branch=current_branch,
                commit_hash=commit_hash,
                commit_message=commit_message,
                tracking_branch=tracking_branch,
                remote_configured=remote_configured,
                remote_reachable=remote_reachable,
                remote_url=remote_url,
                ahead_count=ahead_count,
                behind_count=behind_count,
                is_clean=is_clean,
                dirty_files=dirty_files,
                untracked_files=untracked_files,
            )

    def _remote_health(
        self, repo_dir: Path, tracking_branch: Optional[str]
    ) -> tuple[bool, Optional[bool], Optional[str]]:
        """Determine remote reachability separately from cached tracking refs."""
        remote_name = tracking_branch.split("/", 1)[0] if tracking_branch else "origin"
        ret_url, stdout_url, _ = self._run_git(
            ["remote", "get-url", remote_name], cwd=repo_dir, timeout=5.0
        )
        if ret_url != 0 or not stdout_url.strip():
            return False, None, None
        ret_probe, _, _ = self._run_git(
            ["ls-remote", remote_name], cwd=repo_dir, timeout=5.0
        )
        return True, ret_probe == 0, sanitize_git_url(stdout_url.strip())

    def list_branches(
        self,
        library_id: str,
        timeout: Optional[float] = None,
        repo_path: Optional[Path | str] = None,
    ) -> list[GitBranchInfo]:
        """List all local and remote tracking branches for the library.

        Args:
            library_id: Collection library identifier.
            timeout: Optional operation timeout in seconds.

        Returns:
            list[GitBranchInfo]: List of branch metadata objects.
        """
        with ensure_execution_context():
            logger.debug(
                "git_list_branches_started library_id=%s execution_id=%s",
                library_id,
                execution_id_or_dash(),
            )
            repo_dir = (
                Path(repo_path) if repo_path is not None else self.get_library_dir(library_id)
            )
            ret, stdout, stderr = self._run_git(
                ["branch", "--all", "--format=%(refname)|%(refname:short)|%(HEAD)|%(objectname)"],
                cwd=repo_dir,
                timeout=timeout or 5.0,
            )
            if ret != 0:
                logger.warning(
                    "git_list_branches_failed library_id=%s stderr=%s", library_id, stderr
                )
                return []

            branches: list[GitBranchInfo] = []
            for line in stdout.splitlines():
                line = line.strip()
                if not line:
                    continue
                parts = line.split("|")
                if len(parts) >= 4:
                    refname, short_name, head_marker, obj_name = (
                        parts[0],
                        parts[1],
                        parts[2],
                        parts[3],
                    )
                    is_current = head_marker.strip() == "*"
                    is_remote = refname.startswith("refs/remotes/")
                    remote_name: Optional[str] = None
                    if is_remote:
                        sub = refname[len("refs/remotes/"):]
                        remote_name = sub.split("/")[0] if "/" in sub else None

                    branches.append(
                        GitBranchInfo(
                            name=refname,
                            short_name=short_name,
                            is_remote=is_remote,
                            is_current=is_current,
                            commit_hash=obj_name,
                            remote_name=remote_name,
                        )
                    )

            logger.debug(
                "git_list_branches_completed library_id=%s count=%d execution_id=%s",
                library_id,
                len(branches),
                execution_id_or_dash(),
            )
            return branches

    def checkout(
        self,
        library_id: str,
        branch: str,
        create: bool = False,
        auth: Optional[GitAuthConfig] = None,
        force: bool = False,
        timeout: Optional[float] = None,
        repo_path: Optional[Path | str] = None,
    ) -> GitOperationResult:
        """Checkout a branch with dirty tree safety guard.

        Args:
            library_id: Collection library identifier.
            branch: Branch name to checkout.
            create: If True, creates a new branch (-b).
            auth: Optional authentication configuration.
            force: If True, bypasses dirty check guard.
            timeout: Optional operation timeout in seconds.

        Returns:
            GitOperationResult: Structured operation result.

        Raises:
            GitDiagnosticError: If working tree is dirty or checkout fails.
        """
        with ensure_execution_context():
            logger.info(
                "git_checkout_started library_id=%s branch=%s create=%s force=%s execution_id=%s",
                library_id,
                branch,
                create,
                force,
                execution_id_or_dash(),
            )
            repo_dir = (
                Path(repo_path) if repo_path is not None else self.get_library_dir(library_id)
            )

            # Pre-checkout dirty check guard
            if not force:
                is_dirty, dirty_files = self.check_dirty(library_id, repo_path=repo_path)
                if is_dirty:
                    logger.warning(
                        "git_checkout_blocked_dirty_tree library_id=%s files=%s execution_id=%s",
                        library_id,
                        dirty_files,
                        execution_id_or_dash(),
                    )
                    raise GitDiagnosticError(
                        code=GitDiagnosticErrorCode.DIRTY_WORKING_TREE,
                        message="Cannot checkout branch in a dirty working tree",
                        repo_path=repo_dir,
                        details={"dirty_files": dirty_files},
                    )

            args = ["checkout"]
            if create:
                args.extend(["-b", branch])
            else:
                args.append(branch)

            ret, stdout, stderr = self._run_git(
                args,
                cwd=repo_dir,
                auth=auth,
                timeout=timeout or 10.0,
            )

            if ret != 0:
                err_code = self._classify_git_error(stderr, stdout)
                logger.error(
                    "git_checkout_failed library_id=%s branch=%s code=%s stderr=%s",
                    library_id,
                    branch,
                    err_code,
                    stderr,
                )
                raise GitDiagnosticError(
                    code=err_code,
                    message=f"Git checkout failed: {stderr.strip() or stdout.strip()}",
                    repo_path=repo_dir,
                    details={"stdout": stdout, "stderr": stderr},
                )

            logger.info(
                "git_checkout_success library_id=%s branch=%s execution_id=%s",
                library_id,
                branch,
                execution_id_or_dash(),
            )
            return GitOperationResult(
                success=True,
                operation=GitOperationType.CHECKOUT,
                library_id=library_id,
                repo_path=repo_dir,
                current_branch=branch,
                output=stdout + stderr,
            )

    def commit(
        self,
        library_id: str,
        message: str,
        files: Optional[list[str]] = None,
        auth: Optional[GitAuthConfig] = None,
        timeout: Optional[float] = None,
        repo_path: Optional[Path | str] = None,
    ) -> GitOperationResult:
        """Stage specified (or all dirty) files and create a Git commit.

        Args:
            library_id: Collection library identifier.
            message: Commit message.
            files: Specific files to stage, or None to stage all dirty/untracked files.
            auth: Optional authentication config.
            timeout: Command timeout in seconds.

        Returns:
            GitOperationResult: Result of the commit operation.
        """
        with ensure_execution_context():
            logger.info(
                "git_commit_started library_id=%s execution_id=%s",
                library_id,
                execution_id_or_dash(),
            )
            repo_dir = (
                Path(repo_path) if repo_path is not None else self.get_library_dir(library_id)
            )

            if not message or not message.strip():
                raise GitDiagnosticError(
                    code=GitDiagnosticErrorCode.COMMAND_FAILED,
                    message="Commit message cannot be empty",
                    repo_path=repo_dir,
                )

            if files:
                add_args = ["add", "--"] + list(files)
            else:
                add_args = ["add", "-A"]

            ret_add, stdout_add, stderr_add = self._run_git(
                add_args, cwd=repo_dir, auth=auth, timeout=timeout or 10.0
            )
            if ret_add != 0:
                err_code = self._classify_git_error(stderr_add, stdout_add)
                raise GitDiagnosticError(
                    code=err_code,
                    message=f"Git add failed: {stderr_add.strip() or stdout_add.strip()}",
                    repo_path=repo_dir,
                    details={"stdout": stdout_add, "stderr": stderr_add},
                )

            ret_commit, stdout_commit, stderr_commit = self._run_git(
                ["commit", "-m", message.strip()],
                cwd=repo_dir,
                auth=auth,
                timeout=timeout or 10.0,
            )
            if ret_commit != 0:
                err_code = self._classify_git_error(stderr_commit, stdout_commit)
                raise GitDiagnosticError(
                    code=err_code,
                    message=(
                        f"Git commit failed: {stderr_commit.strip() or stdout_commit.strip()}"
                    ),
                    repo_path=repo_dir,
                    details={"stdout": stdout_commit, "stderr": stderr_commit},
                )

            _, stdout_hash, _ = self._run_git(["rev-parse", "HEAD"], cwd=repo_dir, timeout=5.0)
            commit_hash = stdout_hash.strip() or None

            _, stdout_br, _ = self._run_git(
                ["branch", "--show-current"], cwd=repo_dir, timeout=5.0
            )
            current_branch = stdout_br.strip() or None

            logger.info(
                "git_commit_success library_id=%s hash=%s execution_id=%s",
                library_id,
                commit_hash,
                execution_id_or_dash(),
            )
            return GitOperationResult(
                success=True,
                operation=GitOperationType.COMMIT,
                library_id=library_id,
                repo_path=repo_dir,
                commit_hash=commit_hash,
                current_branch=current_branch,
                message=message.strip(),
                output=stdout_commit + stderr_commit,
            )

    def push(
        self,
        library_id: str,
        remote: str = "origin",
        branch: Optional[str] = None,
        auth: Optional[GitAuthConfig] = None,
        set_upstream: bool = True,
        timeout: Optional[float] = None,
        repo_path: Optional[Path | str] = None,
    ) -> GitOperationResult:
        """Push local commits to remote tracking branch with transient auth credentials.

        Args:
            library_id: Collection library identifier.
            remote: Remote name, defaults to "origin".
            branch: Branch to push, defaults to current active branch.
            auth: Optional authentication config.
            set_upstream: Whether to set upstream tracking (-u).
            timeout: Network timeout in seconds.

        Returns:
            GitOperationResult: Result of the push operation.
        """
        with ensure_execution_context():
            logger.info(
                "git_push_started library_id=%s remote=%s branch=%s execution_id=%s",
                library_id,
                remote,
                branch,
                execution_id_or_dash(),
            )
            repo_dir = (
                Path(repo_path) if repo_path is not None else self.get_library_dir(library_id)
            )

            if not branch:
                _, stdout_br, _ = self._run_git(
                    ["branch", "--show-current"], cwd=repo_dir, timeout=5.0
                )
                branch = stdout_br.strip() or None

            push_args = ["push"]
            if set_upstream and branch:
                push_args.extend(["-u", remote, branch])
            elif branch:
                push_args.extend([remote, branch])
            else:
                push_args.append(remote)

            ret, stdout, stderr = self._run_git(
                push_args,
                cwd=repo_dir,
                auth=auth,
                timeout=timeout or self.default_timeout,
            )
            if ret != 0:
                err_code = self._classify_git_error(stderr, stdout)
                raise GitDiagnosticError(
                    code=err_code,
                    message=f"Git push failed: {stderr.strip() or stdout.strip()}",
                    repo_path=repo_dir,
                    details={"stdout": stdout, "stderr": stderr},
                )

            logger.info(
                "git_push_success library_id=%s branch=%s execution_id=%s",
                library_id,
                branch,
                execution_id_or_dash(),
            )
            return GitOperationResult(
                success=True,
                operation=GitOperationType.PUSH,
                library_id=library_id,
                repo_path=repo_dir,
                current_branch=branch,
                output=stdout + stderr,
            )

    def delete_library(self, library_id: str) -> bool:
        """Delete a local collection library directory from disk.

        Args:
            library_id: Collection library identifier.

        Returns:
            bool: True if directory existed and was deleted, False otherwise.
        """
        with ensure_execution_context():
            repo_dir = self.get_library_dir(library_id)
            if repo_dir.exists():
                shutil.rmtree(repo_dir, ignore_errors=True)
                logger.info(
                    "git_library_deleted library_id=%s path=%s execution_id=%s",
                    library_id,
                    repo_dir,
                    execution_id_or_dash(),
                )
                return True
            logger.debug(
                "git_library_delete_skipped_not_found library_id=%s path=%s execution_id=%s",
                library_id,
                repo_dir,
                execution_id_or_dash(),
            )
            return False

    def delete_library_at(self, repo_path: Path | str, library_id: str) -> bool:
        """Delete an explicitly resolved managed path after its caller checked containment."""
        with ensure_execution_context():
            path = Path(repo_path)
            if not path.exists():
                return False
            shutil.rmtree(path)
            logger.info(
                "git_library_deleted library_id=%s execution_id=%s",
                library_id,
                execution_id_or_dash(),
            )
            return True

    def commit_at(
        self,
        repo_path: Path | str,
        library_id: str,
        message: str,
        files: Optional[list[str]] = None,
        auth: Optional[GitAuthConfig] = None,
        timeout: Optional[float] = None,
    ) -> GitOperationResult:
        """Commit in an explicitly resolved local repository."""
        with ensure_execution_context():
            return self.commit(
                library_id,
                message=message,
                files=files,
                auth=auth,
                timeout=timeout,
                repo_path=repo_path,
            )

    def push_at(
        self,
        repo_path: Path | str,
        library_id: str,
        remote: str = "origin",
        branch: Optional[str] = None,
        auth: Optional[GitAuthConfig] = None,
        set_upstream: bool = True,
        timeout: Optional[float] = None,
    ) -> GitOperationResult:
        """Push from an explicitly resolved local repository."""
        with ensure_execution_context():
            return self.push(
                library_id,
                remote=remote,
                branch=branch,
                auth=auth,
                set_upstream=set_upstream,
                timeout=timeout,
                repo_path=repo_path,
            )

    def check_dirty_at(
        self, repo_path: Path | str, library_id: str
    ) -> tuple[bool, list[str]]:
        """Check a registered repository without interpreting its path as an ID."""
        with ensure_execution_context():
            return self.check_dirty(library_id, repo_path=repo_path)

    def status_at(self, repo_path: Path | str, library_id: str) -> GitRepoStatus:
        """Read status from an explicitly resolved repository path."""
        with ensure_execution_context():
            return self.status(library_id, repo_path=repo_path)

    def pull_at(
        self,
        repo_path: Path | str,
        library_id: str,
        remote: str = "origin",
        branch: Optional[str] = None,
        auth: Optional[GitAuthConfig] = None,
        force: bool = False,
        timeout: Optional[float] = None,
    ) -> GitOperationResult:
        """Pull from an explicitly resolved repository path."""
        with ensure_execution_context():
            return self.pull(
                library_id,
                remote=remote,
                branch=branch,
                auth=auth,
                force=force,
                timeout=timeout,
                repo_path=repo_path,
            )

    def checkout_at(
        self,
        repo_path: Path | str,
        library_id: str,
        branch: str,
        create: bool = False,
        auth: Optional[GitAuthConfig] = None,
        force: bool = False,
        timeout: Optional[float] = None,
    ) -> GitOperationResult:
        """Checkout a branch in an explicitly resolved repository path."""
        with ensure_execution_context():
            return self.checkout(
                library_id,
                branch=branch,
                create=create,
                auth=auth,
                force=force,
                timeout=timeout,
                repo_path=repo_path,
            )

    def list_branches_at(
        self,
        repo_path: Path | str,
        library_id: str,
        timeout: Optional[float] = None,
    ) -> list[GitBranchInfo]:
        """List branches from an explicitly resolved repository path."""
        with ensure_execution_context():
            return self.list_branches(library_id, timeout=timeout, repo_path=repo_path)
