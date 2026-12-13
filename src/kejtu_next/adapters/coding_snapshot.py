"""Capture the checkout visible to a worker. Invoked as a trusted helper in a read-only mount."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def snapshot(checkout, baseline=None):
    """Save HEAD plus inherited working changes, or diff the working files from that saved state."""
    with tempfile.TemporaryDirectory() as temp:
        scratch = Path(temp)
        repo = scratch / 'repo'
        env = dict(PATH='/usr/bin', HOME=temp, LC_ALL='C', GIT_CONFIG_NOSYSTEM='1',
                   GIT_CONFIG_GLOBAL='/dev/null', GIT_ATTR_NOSYSTEM='1', GIT_OPTIONAL_LOCKS='0')

        def git(*args, data=b'', index=None):
            extra = dict(GIT_INDEX_FILE=str(index)) if index is not None else {}
            return subprocess.run(['/usr/bin/git', *args], cwd=checkout, env=env | extra, input=data,
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True).stdout

        fmt = git('rev-parse', '--show-object-format').strip().decode('ascii')
        git('init', '--bare', '-q', '--template=', '--object-format='+fmt, str(repo))
        env['GIT_ALTERNATE_OBJECT_DIRECTORIES'] = str(checkout / '.git/objects')
        opts = ('--git-dir='+str(repo), '--work-tree='+str(checkout))
        empty = git(*opts, 'mktree').strip().decode('ascii')
        if baseline is None:
            try:
                anchor = git('rev-parse', '--verify', '--quiet', 'HEAD^{tree}').strip().decode('ascii')
            except subprocess.CalledProcessError as error:
                if error.returncode != 1:
                    raise
                anchor = empty  # New repo with no commits.
            before = anchor
        else:
            anchor_bytes, inherited = baseline.split(b'\n', 1)
            anchor = anchor_bytes.decode('ascii')
            if len(anchor) != len(empty) or any(c not in '0123456789abcdef' for c in anchor):
                raise ValueError('Invalid recorded baseline tree.')
            prior = scratch / 'prior-index'
            git(*opts, 'read-tree', anchor, index=prior)
            if inherited:
                git(*opts, 'apply', '--cached', '--binary', '--whitespace=nowarn', '-', data=inherited, index=prior)
            before = git(*opts, 'write-tree', index=prior).strip().decode('ascii')

        # Read the real index only to enumerate tracked and non-ignored files. Hash working bytes
        # through a fresh index and trusted Git configuration, including staged and untracked files.
        excluded = checkout / '.git/info/exclude'
        excludes = ['--exclude-from=' + str(excluded)] if excluded.is_file() else []
        names = git(*opts, 'ls-files', '--cached', '--others', '--exclude-standard', *excludes, '-z',
                    index=checkout / '.git/index')
        working = []
        for name in names.split(b'\0'):
            if not name:
                continue
            path = checkout / os.fsdecode(name)
            if not path.is_symlink() and path.is_dir():
                if (name.endswith(b'/') or (path / '.git').exists() or
                    git(*opts, 'ls-files', '--stage', '--', os.fsdecode(name),
                        index=checkout / '.git/index').startswith(b'160000 ')):
                    raise ValueError('A nested Git checkout needs its own review.')
                # A tracked file may have been replaced by a directory. Its children
                # already have their own entries and the fresh index omits the old file.
                continue
            working.append(name)
        current = scratch / 'working-index'
        git(*opts, 'read-tree', '--empty', index=current)
        git(*opts, 'update-index', '--add', '--remove', '-z', '--stdin',
            data=b''.join(name + b'\0' for name in working), index=current)
        after = git(*opts, 'write-tree', index=current).strip().decode('ascii')
        patch = git(*opts, 'diff-tree', '-r', '-p', '--binary', '--full-index', '--no-commit-id',
                    '--no-ext-diff', '--no-textconv', '--no-renames', '--no-color', before, after, '--')
        return (anchor if baseline is None else after).encode('ascii') + b'\n' + patch


if __name__ == '__main__':
    try:
        sys.stdout.buffer.write(snapshot(Path('/work'), sys.stdin.buffer.read() or None))
    except subprocess.CalledProcessError as error:
        sys.exit('Git could not compare this checkout with its saved baseline. ' +
                 error.stderr.decode('utf-8', 'replace').strip()[:1000])
    except (OSError, ValueError) as error:
        sys.exit(str(error))
