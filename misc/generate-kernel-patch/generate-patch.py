#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""
Generate xpadneo Kernel Integration Patch

This script automatically generates a kernel patch to integrate xpadneo
into a Linux kernel git repository, along with the required udev rules.

- It uses git plumbing to build the patch commit directly in the object
  database of the kernel repository, without checking out any files.
- It defaults to HEAD of the kernel repository and of xpadneo if no ref
  is given.

Usage: generate-patch.py [--xpadneo-ref <ref>] <kernel-git-tree> [<kernel-ref>]
Example: generate-patch.py ../linux v6.18

Output:
  - misc/generate-kernel-patch/out/xpadneo-<version>/linux-<version>/
    - xpadneo-kernel-integration.patch - Kernel patch
    - 60-xpadneo-kernel.rules - Udev rules for device permissions
    - 70-xpadneo-kernel-disable-hidraw.rules - Udev rules to disable hidraw

Requirements:
  - xpadneo as a git clone, v0.10.5 or later
  - kernel git repository (may be bare), kernel 5.18 or later
  - git identity for the author and the Signed-off-by line of the patch
"""

import argparse
import functools
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
from pathlib import Path


class Colors:
    """ANSI color codes, disabled if the output does not go to a terminal (e.g. package build logs)"""

    _ENABLED = sys.stdout.isatty() and sys.stderr.isatty()
    RED = "\033[0;31m" if _ENABLED else ""
    GREEN = "\033[0;32m" if _ENABLED else ""
    YELLOW = "\033[1;33m" if _ENABLED else ""
    BLUE = "\033[0;34m" if _ENABLED else ""
    NC = "\033[0m" if _ENABLED else ""


class GeneratorError(Exception):
    """Expected error which is reported without a traceback"""


def error(msg):
    """Print error message and exit"""
    print(f"{Colors.RED}ERROR: {msg}{Colors.NC}", file=sys.stderr)
    sys.exit(1)


def warning(msg):
    """Print warning message"""
    print(f"{Colors.YELLOW}WARNING: {msg}{Colors.NC}", file=sys.stderr)


def info(msg):
    """Print info message"""
    print(f"{Colors.BLUE}INFO: {msg}{Colors.NC}")


def success(msg):
    """Print success message"""
    print(f"{Colors.GREEN}SUCCESS: {msg}{Colors.NC}")


def run_command(args, cwd=None, stdin=None, env=None, text=True):
    """Run a command and return its stdout, stripped if text is set"""
    cmd_display = " ".join(shlex.quote(arg) for arg in args)
    try:
        result = subprocess.run(args, cwd=cwd, input=stdin, env=env, capture_output=True, text=text, check=False)
    except OSError as e:
        raise GeneratorError(f"Could not run {cmd_display}: {e}") from e
    if result.returncode != 0:
        stdout, stderr = result.stdout, result.stderr
        if not text:
            stdout = stdout.decode(errors="replace")
            stderr = stderr.decode(errors="replace")
        if stdout:
            print(f"STDOUT: {stdout}", file=sys.stderr)
        if stderr:
            print(f"STDERR: {stderr}", file=sys.stderr)
        raise GeneratorError(f"Command failed with exit code {result.returncode}: {cmd_display}")
    return result.stdout.strip() if text else result.stdout


@functools.lru_cache(maxsize=None)
def git_base_env():
    """Return the environment without the variables which bind git to a repository"""
    try:
        result = subprocess.run(["git", "rev-parse", "--local-env-vars"], capture_output=True, text=True, check=False)
    except OSError as e:
        raise GeneratorError(f"Could not run git: {e}") from e
    # Git hooks and "git rebase --exec" set these for their own repository. Configuration passed through the
    # environment is part of the list but has to stay.
    local_vars = [name for name in result.stdout.split() if not name.startswith("GIT_CONFIG")]
    return {name: value for name, value in os.environ.items() if name not in local_vars}


class GitRepo:
    """Minimal git plumbing wrapper for one repository, optionally using a separate index file"""

    def __init__(self, path, index_file=None):
        self.path = path
        self.env = {**git_base_env()}
        if index_file:
            self.env["GIT_INDEX_FILE"] = str(index_file)

    def git(self, *args, stdin=None, env=None, text=True):
        """Run a git command in the repository and return its stdout"""
        return run_command(["git", *args], cwd=self.path, stdin=stdin, env={**self.env, **(env or {})}, text=text)

    def _succeeds(self, *args):
        result = subprocess.run(["git", *args], cwd=self.path, env=self.env, capture_output=True, check=False)
        return result.returncode == 0

    def resolve_commit(self, ref):
        """Return the commit hash of a ref, so all steps use the same commit"""
        if not self._succeeds("rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}"):
            raise GeneratorError(f"Unknown commit '{ref}' in {self.path}")
        return self.git("rev-parse", "--verify", f"{ref}^{{commit}}")

    def exists(self, commit, path):
        """Check whether a path exists in a commit"""
        return self._succeeds("cat-file", "-e", f"{commit}:{path}")

    def read_blob(self, commit, path):
        """Return the raw content of a file in a commit"""
        if not self.exists(commit, path):
            raise GeneratorError(f"{path} not found in commit {commit[:12]} of {self.path}")
        return self.git("cat-file", "blob", f"{commit}:{path}", text=False)

    def read_text(self, commit, path):
        """Return the content of a text file in a commit"""
        try:
            return self.read_blob(commit, path).decode()
        except UnicodeDecodeError as e:
            raise GeneratorError(f"Could not decode {path}: {e}") from e

    def list_files(self, commit, path):
        """Return the names of the regular files directly below a directory of a commit"""
        names = []
        for entry in self.git("ls-tree", "-z", f"{commit}:{path}").split("\0"):
            if not entry:
                continue
            meta, name = entry.split("\t", 1)
            mode, obj_type, _ = meta.split()
            if obj_type == "blob" and mode in ("100644", "100755"):
                names.append(name)
        return names

    def write_blob(self, content):
        """Write content to the object database and return its hash"""
        if isinstance(content, str):
            content = content.encode()
        return self.git("hash-object", "-w", "--stdin", stdin=content, text=False).decode().strip()


def check_git_repo(path, what):
    """Fail with the reason given by git if the path is not a git repository, bare repositories included"""
    if not path.is_dir():
        raise GeneratorError(f"{what} not found: '{path}'")
    result = subprocess.run(
        ["git", "rev-parse", "--git-dir"], cwd=path, env=git_base_env(), capture_output=True, text=True, check=False
    )
    if result.returncode != 0:
        raise GeneratorError(f"{what} is not a git repository: '{path}'\n{result.stderr.strip()}")


def read_file(path):
    """Read a text file, failing with a readable error if it is missing"""
    try:
        return path.read_text()
    except (OSError, UnicodeDecodeError) as e:
        raise GeneratorError(f"Could not read {path}: {e}") from e


def get_xpadneo_version(xpadneo_repo, xpadneo_commit):
    """Detect xpadneo version from git"""
    return xpadneo_repo.git("describe", "--tags", "--always", xpadneo_commit)


def get_kernel_version(kernel_repo, kernel_commit):
    """Extract the kernel version from the top-level Makefile of a commit"""
    content = kernel_repo.read_text(kernel_commit, "Makefile")
    version_match = re.search(r"^VERSION\s*=\s*(\d+)", content, re.MULTILINE)
    patchlevel_match = re.search(r"^PATCHLEVEL\s*=\s*(\d+)", content, re.MULTILINE)
    sublevel_match = re.search(r"^SUBLEVEL\s*=\s*(\d+)", content, re.MULTILINE)
    extraversion_match = re.search(r"^EXTRAVERSION\s*=[ \t]*(\S*)", content, re.MULTILINE)
    extraversion = extraversion_match.group(1) if extraversion_match else ""
    if not (version_match and patchlevel_match and sublevel_match):
        raise GeneratorError("Could not determine kernel version from Makefile, not a kernel source tree?")
    return f"{version_match.group(1)}.{patchlevel_match.group(1)}.{sublevel_match.group(1)}{extraversion}"


def generate_makefile(objects, xpadneo_version):
    """Generate the in-tree kbuild Makefile for the given objects"""
    lines = [
        "# SPDX-License-Identifier: GPL-2.0-only",
        "",
        f"ccflags-y += -DVERSION={xpadneo_version}",
        "obj-$(CONFIG_HID_XPADNEO) += hid-xpadneo.o",
        "",
        "hid-xpadneo-y += \\",
    ]
    lines += [f"\t{obj} \\" for obj in objects[:-1]]
    lines.append(f"\t{objects[-1]}")
    return "\n".join(lines) + "\n"


def find_kconfig_insertion_point(kconfig_content):
    """Find the end of the "Special HID drivers" menu to insert the xpadneo Kconfig entry"""
    lines = kconfig_content.split("\n")
    in_menu = False
    for i, line in enumerate(lines):
        if line.strip() == 'menu "Special HID drivers"':
            in_menu = True
        elif in_menu and line.strip() == "endmenu":
            return i
    return None


def filter_non_comment_lines(content, exclude_substring=None):
    """Return non-empty non-comment lines, optionally excluding lines containing a substring."""
    filtered = []
    for raw_line in content.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if exclude_substring and exclude_substring in line:
            continue
        filtered.append(line)
    return "\n".join(filtered) + ("\n" if filtered else "")


DEVICE_ENTRY = re.compile(r"\bHID_(\w+)_DEVICE\(\s*(\w+)\s*,\s*(\w+)\s*\)")


def get_claimed_devices(files):
    """Return the devices of the xpadneo device table as (bus, vendor, product) tuples"""
    devices = set()
    for path, content in files.items():
        if not path.endswith(".c"):
            continue
        for bus, vendor, product in DEVICE_ENTRY.findall(content.decode(errors="replace")):
            try:
                devices.add((bus, vendor, int(product, 16)))
            except ValueError:
                raise GeneratorError(f"Device ID {product} in {path} is not a hex number") from None
    if not devices:
        raise GeneratorError("Could not find the device table in the xpadneo sources")
    return devices


def add_xpadneo_driver(files, xpadneo_repo, xpadneo_commit, script_dir, xpadneo_version):
    """Add the xpadneo driver sources with their Kconfig and Makefile to the files of the patch"""
    xpadneo_src = "hid-xpadneo/src/xpadneo"
    xpadneo_dest = "drivers/hid/xpadneo"

    # Copy only the driver sources, leave out documentation and other files.
    sources = [name for name in xpadneo_repo.list_files(xpadneo_commit, xpadneo_src) if name.endswith((".c", ".h"))]
    for name in sources:
        files[f"{xpadneo_dest}/{name}"] = xpadneo_repo.read_blob(xpadneo_commit, f"{xpadneo_src}/{name}")

    info("Creating xpadneo Kconfig and Makefile...")
    files[f"{xpadneo_dest}/Kconfig"] = read_file(script_dir / "xpadneo.Kconfig")

    # Generate the in-tree Makefile from the object list of the module Makefile.
    src_makefile_content = xpadneo_repo.read_text(xpadneo_commit, "hid-xpadneo/src/Makefile")
    objects = []
    for line in src_makefile_content.splitlines():
        if not line.lstrip().startswith("#"):
            objects += re.findall(r"\bxpadneo/([\w.-]+\.o)(?!\S)", line)
    if not objects:
        raise GeneratorError("Could not find any objects in hid-xpadneo/src/Makefile")
    # A source file missing in the list would only fail later, when the kernel links the module.
    if sorted(objects) != sorted(name[:-2] + ".o" for name in sources if name.endswith(".c")):
        raise GeneratorError("The objects in hid-xpadneo/src/Makefile do not match the source files")
    files[f"{xpadneo_dest}/Makefile"] = generate_makefile(objects, xpadneo_version)


def modify_hid_kconfig(kconfig_content):
    """Source the xpadneo Kconfig from the special HID drivers menu"""
    insertion_point = find_kconfig_insertion_point(kconfig_content)
    if insertion_point is None:
        raise GeneratorError("Could not find suitable insertion point in drivers/hid/Kconfig")
    lines = kconfig_content.split("\n")
    lines[insertion_point:insertion_point] = ['source "drivers/hid/xpadneo/Kconfig"', ""]
    return "\n".join(lines)


def modify_hid_makefile(makefile_content):
    """Add the xpadneo directory to the HID Makefile"""
    if not makefile_content.endswith("\n"):
        makefile_content += "\n"
    return makefile_content + "\nobj-$(CONFIG_HID_XPADNEO)\t+= xpadneo/\n"


def modify_hid_microsoft(ms_content, ids_content, claimed_devices):
    """Compile the entries of hid-microsoft.c for devices claimed by xpadneo only if xpadneo is disabled"""
    defines = dict(re.findall(r"^#define\s+(\w+)\s+(0x[0-9A-Fa-f]+)\b", ids_content, re.MULTILINE))
    lines = ms_content.split("\n")

    first_entry_start_idx = -1
    last_entry_end_idx = -1
    entry_count = 0

    # Match by device ID: the names of the Xbox controller IDs differ between kernel versions.
    for i, line in enumerate(lines):
        entry = DEVICE_ENTRY.search(line)
        if not entry:
            continue
        bus, vendor, product = entry.groups()
        try:
            product_id = int(defines.get(product, product), 16)
        except ValueError:
            raise GeneratorError(f"Could not resolve device ID {product} in hid-microsoft.c") from None
        if (bus, vendor, product_id) not in claimed_devices:
            continue
        entry_count += 1
        if first_entry_start_idx == -1:
            first_entry_start_idx = i
        # Extend to the end of this table entry.
        entry_end = i
        while entry_end < len(lines) and "}," not in lines[entry_end]:
            entry_end += 1
        last_entry_end_idx = max(last_entry_end_idx, entry_end)

    if first_entry_start_idx == -1:
        raise GeneratorError("No entries for devices of xpadneo found in hid-microsoft.c to wrap.")

    # Do not wrap unrelated entries placed between the entries of xpadneo devices.
    block = lines[first_entry_start_idx : last_entry_end_idx + 1]
    if sum(bool(DEVICE_ENTRY.search(line)) for line in block) != entry_count:
        raise GeneratorError("Entries for devices of xpadneo in hid-microsoft.c are not a contiguous block")

    new_ms_lines = [
        *lines[:first_entry_start_idx],
        "#if !IS_ENABLED(CONFIG_HID_XPADNEO)",
        *block,
        "#endif",
        *lines[last_entry_end_idx + 1 :],
    ]
    return "\n".join(new_ms_lines)


def modify_hid_files(files, kernel_repo, kernel_commit):
    """Add the modified HID subsystem files to the files of the patch"""
    claimed_devices = get_claimed_devices(files)
    ids_content = kernel_repo.read_text(kernel_commit, "drivers/hid/hid-ids.h")
    for name, modify in (
        ("Kconfig", modify_hid_kconfig),
        ("Makefile", modify_hid_makefile),
        ("hid-microsoft.c", lambda content: modify_hid_microsoft(content, ids_content, claimed_devices)),
    ):
        path = f"drivers/hid/{name}"
        info(f"Modifying {path}...")
        files[path] = modify(kernel_repo.read_text(kernel_commit, path))


def get_signoff(kernel_repo):
    """Return a Signed-off-by trailer for the committer identity configured for the kernel repository"""
    ident = kernel_repo.git("var", "GIT_COMMITTER_IDENT")
    # The identity ends with the timestamp and the timezone, strip both.
    return f"Signed-off-by: {ident.rsplit(' ', 2)[0]}"


def export_patch(files, kernel_repo, kernel_commit, script_dir, xpadneo_version, date):
    """Commit the files on top of the kernel commit with git plumbing and return the commit as a patch"""
    info("Generating patch from git commit...")
    # Build the tree in the temporary index, neither the index nor a worktree of the kernel repository is touched.
    kernel_repo.git("read-tree", kernel_commit)
    index_info = "".join(
        f"100644 {kernel_repo.write_blob(content)}\t{path}\n" for path, content in sorted(files.items())
    )
    kernel_repo.git("update-index", "--index-info", stdin=index_info)
    tree = kernel_repo.git("write-tree")

    commit_tmpl = read_file(script_dir / "commit-message.tmpl")
    commit_msg = commit_tmpl.format(xpadneo_version=xpadneo_version).rstrip("\n")
    commit_msg += "\n" + get_signoff(kernel_repo) + "\n"

    # Create the commit, it is not referenced by any branch and left to the garbage collection of git. It gets
    # the given date instead of the current time, so the same input yields the same patch.
    commit = kernel_repo.git(
        "commit-tree",
        tree,
        "-p",
        kernel_commit,
        "-F",
        "-",
        stdin=commit_msg,
        env={"GIT_AUTHOR_DATE": date, "GIT_COMMITTER_DATE": date},
    )
    # Set the options which the git configuration of the user could change. The patch is returned as bytes
    # because it has to carry the files unchanged.
    patch_content = kernel_repo.git(
        "format-patch",
        "-1",
        "--stdout",
        "--src-prefix=a/",
        "--dst-prefix=b/",
        "-U3",
        "--subject-prefix=PATCH",
        "--no-numbered",
        "--no-attach",
        "--no-thread",
        "--no-cover-letter",
        "--no-base",
        "--no-signature",
        commit,
        text=False,
    )
    if not patch_content:
        raise GeneratorError("Failed to generate patch with 'git format-patch'.")
    return patch_content


def generate_udev_rules(xpadneo_repo, xpadneo_commit, loader_rules_file, hidraw_rules_file):
    """Generate the udev rules for the in-tree driver"""
    info("Generating udev rules...")
    rules_dir = "hid-xpadneo/etc-udev-rules.d"

    # Generate cleaned loader rules (without comments and the rebind rule). The patch keeps hid-microsoft from
    # claiming the devices, so no rebind is needed. Keep the marker rules: the hidraw rules need them.
    rules60_content = xpadneo_repo.read_text(xpadneo_commit, f"{rules_dir}/60-xpadneo.rules")
    rules60_content = filter_non_comment_lines(rules60_content, exclude_substring="ATTR{driver/unbind}")
    if "ID_XPADNEO_SUPPORTED" not in rules60_content:
        raise GeneratorError("Marker rules not found in 60-xpadneo.rules")
    loader_rules_file.write_text(rules60_content)

    rules70_content = xpadneo_repo.read_text(xpadneo_commit, f"{rules_dir}/70-xpadneo-disable-hidraw.rules")
    hidraw_rules_file.write_text(filter_non_comment_lines(rules70_content))


def print_banner(title):
    """Print a section banner"""
    print("=" * 60)
    print(f"  {title}")
    print("=" * 60)
    print()


def print_summary(patch_file, patch_content, loader_rules_file, hidraw_rules_file):
    """Print the summary of the generated files"""
    patch_size = patch_file.stat().st_size
    file_count_str = re.search(rb"(\d+)\s+files? changed", patch_content)
    file_count = int(file_count_str.group(1)) if file_count_str else 0

    print()
    print_banner("Patch Generation Complete")
    success(f"Patch file: {patch_file}")
    success("Udev rules:")
    success(f"  - {loader_rules_file}")
    success(f"  - {hidraw_rules_file}")
    print()
    info(f"Patch size: {patch_size / 1024:.1f} KB")
    info(f"Files modified/added: {file_count}")
    print()


def run_patch_generation(kernel_repo_path, xpadneo_repo_path, kernel_ref, xpadneo_ref, out_dir, script_dir):
    """Main patch generation function"""
    work_dir = Path(tempfile.mkdtemp(dir=out_dir, prefix="work-"))

    kernel_repo = GitRepo(kernel_repo_path, index_file=work_dir / "index")
    xpadneo_repo = GitRepo(xpadneo_repo_path)

    try:
        # Resolve the refs once, so all steps use the same commits.
        kernel_commit = kernel_repo.resolve_commit(kernel_ref)
        xpadneo_commit = xpadneo_repo.resolve_commit(xpadneo_ref)

        kernel_version = get_kernel_version(kernel_repo, kernel_commit)

        info("Detecting xpadneo version...")
        xpadneo_version = get_xpadneo_version(xpadneo_repo, xpadneo_commit)
        info(f"xpadneo version: {xpadneo_version}")

        final_output_dir = out_dir / f"xpadneo-{xpadneo_version}" / f"linux-{kernel_version}"
        # Generate into the work directory and move the files into place only on success, so a failed run
        # neither leaves partial output behind nor removes the output of a previous run.
        staging_dir = work_dir / "output"
        staging_dir.mkdir()

        patch_file = final_output_dir / "xpadneo-kernel-integration.patch"
        udev_rules_file_loader = final_output_dir / "60-xpadneo-kernel.rules"
        udev_rules_file_hidraw = final_output_dir / "70-xpadneo-kernel-disable-hidraw.rules"

        print_banner("xpadneo Kernel Integration Patch Generator")
        info(f"Target kernel version: {kernel_version} (from ref: {kernel_ref})")
        info(f"Kernel repository: {kernel_repo_path}")
        info(f"xpadneo repository: {xpadneo_repo_path} (from ref: {xpadneo_ref})")
        print()
        info("Output files:")
        info(f"  - Kernel patch: {patch_file}")
        info("  - Udev rules:")
        info(f"    - {udev_rules_file_loader}")
        info(f"    - {udev_rules_file_hidraw}")
        print()

        # Sanity checks before building the patch.
        if not xpadneo_repo.exists(xpadneo_commit, "hid-xpadneo/src/xpadneo"):
            raise GeneratorError("xpadneo source directory not found: hid-xpadneo/src/xpadneo")
        if kernel_repo.exists(kernel_commit, "drivers/hid/xpadneo"):
            raise GeneratorError("xpadneo directory already exists in kernel tree. Please use a clean kernel source.")

        # The rules come first: they fail for an xpadneo commit which is too old, before anything is written to
        # the kernel repository.
        generate_udev_rules(
            xpadneo_repo,
            xpadneo_commit,
            staging_dir / udev_rules_file_loader.name,
            staging_dir / udev_rules_file_hidraw.name,
        )

        # Collect the new and modified files of the patch as path -> content.
        files = {}
        add_xpadneo_driver(files, xpadneo_repo, xpadneo_commit, script_dir, xpadneo_version)
        modify_hid_files(files, kernel_repo, kernel_commit)

        xpadneo_date = xpadneo_repo.git("show", "-s", "--format=%cI", xpadneo_commit)
        patch_content = export_patch(files, kernel_repo, kernel_commit, script_dir, xpadneo_version, xpadneo_date)
        (staging_dir / patch_file.name).write_bytes(patch_content)

        # Replace the output of a previous run only after all files were generated. It is moved aside and removed
        # with the work directory.
        final_output_dir.parent.mkdir(parents=True, exist_ok=True)
        if final_output_dir.exists():
            final_output_dir.rename(work_dir / "previous")
        staging_dir.rename(final_output_dir)

        print_summary(patch_file, patch_content, udev_rules_file_loader, udev_rules_file_hidraw)

    finally:
        info("Cleaning up temporary files...")
        if work_dir.exists():
            # Do not let a failing cleanup hide the original error.
            try:
                shutil.rmtree(work_dir)
            except OSError as e:
                warning(f"Could not remove {work_dir}: {e}")


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description="Generate xpadneo Kernel Integration Patch.", formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("kernel_repo", help="Path to the Linux kernel git repository.")
    parser.add_argument(
        "kernel_ref",
        nargs="?",
        help="Optional: A git tag, branch, or commit hash for the kernel to use.\nDefaults to HEAD of the repository.",
        default="HEAD",
    )
    parser.add_argument(
        "--xpadneo-ref",
        help="A git tag, branch, or commit hash for xpadneo to use.\nDefaults to HEAD of the repository.",
        default="HEAD",
    )

    args = parser.parse_args()

    # Keep the order of messages on stdout and stderr in build logs, and clean up if the build is cancelled.
    sys.stdout.reconfigure(line_buffering=True)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))

    script_dir = Path(__file__).parent.absolute()
    xpadneo_repo_path = (script_dir / "../../").resolve()
    kernel_repo_path = Path(args.kernel_repo).resolve()

    try:
        check_git_repo(kernel_repo_path, "Kernel repository")
        check_git_repo(xpadneo_repo_path, "xpadneo repository")

        # The xpadneo sources are taken from a commit, so local changes would be silently ignored.
        if args.xpadneo_ref == "HEAD" and GitRepo(xpadneo_repo_path).git("status", "--porcelain", "--", "hid-xpadneo"):
            warning("Uncommitted changes in hid-xpadneo/ are not included in the patch.")

        out_dir = script_dir / "out"
        try:
            out_dir.mkdir(exist_ok=True)
        except OSError as e:
            raise GeneratorError(f"Could not create the output directory: {e}") from e

        run_patch_generation(
            kernel_repo_path, xpadneo_repo_path, args.kernel_ref, args.xpadneo_ref, out_dir, script_dir
        )
        success("All files generated in 'out' directory.")
    except GeneratorError as e:
        error(str(e))
    except KeyboardInterrupt:
        print("\n\nInterrupted by user.", file=sys.stderr)
        sys.exit(130)


if __name__ == "__main__":
    main()
