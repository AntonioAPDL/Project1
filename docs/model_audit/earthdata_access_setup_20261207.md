# Earthdata access setup: 7 December 2026

The isolated client is prepared. **Authentication has not been attempted.**
The next step requires the account owner's private terminal because the official
client prompts for a username and password. Credentials must not be sent in
chat, command arguments or captured output.

## Command for the account owner

Run this yourself in a private terminal on the project machine, without piping,
redirecting or recording the session:

```sh
/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/earthdata_access_20261207_r01/venv/bin/python /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/earthdata_access_20261207_r01/setup_earthdata_access.py login
```

This is one command. No preceding shell variable assignment is required.
The official client asks for the username and a hidden password. After the
success message, reply **done** in chat. No password or token output is needed.
If the command reports an existing credential file or conflicting environment
setting, stop and report only that category; the helper leaves existing files
unchanged and does not display their contents.

## Prepared environment and exact behavior

The default `python3` is 3.9.9. The available `/usr/bin/python3.11` is 3.11.13.
The published `earthaccess==0.17.0` requires Python >=3.11, so it was installed
in the runtime's own virtual environment. Global Python packages, shell startup
files and model environments were not modified.
[PyPI release metadata](https://pypi.org/pypi/earthaccess/0.17.0/json).

[`setup_earthdata_access.py`](../../scripts/setup_earthdata_access.py) separates
three commands:

| Command | Operation |
|---|---|
| `plan` (default) | Prints preparation information; no network or authentication |
| `prepare` | Creates a fresh runtime venv, installs the pinned public PyPI client and records resolved dependencies; no authentication |
| `login` | Requires the prepared interpreter and an interactive terminal, then invokes the official interactive login |

Only `login` calls
`earthaccess.login(strategy="interactive", persist=True)`. The official client
uses `getpass` for the password and persists successful credentials in
`~/.netrc`. It may also create `~/.urs_cookies` and `~/.dodsrc` when absent.
[Official authentication API](https://earthaccess.readthedocs.io/en/v0.17.0/api/auth/auth/),
[versioned authentication implementation](https://github.com/earthaccess-dev/earthaccess/blob/v0.17.0/earthaccess/auth.py).

The library's persistence routine rewrites the parsed netrc file rather than
preserving its original bytes. This helper therefore refuses **any existing
`.netrc`**, including a symlink, before asking for credentials. It also refuses
an alternate `NETRC` setting, Earthdata authentication environment overrides,
and conflicting cookie/config paths. It does not merge, parse, back up, print
or delete existing credential files.
[Versioned netrc writer](https://github.com/sloria/tinynetrc/blob/1.3.1/tinynetrc.py).

For a new successful setup, the official client sets `.netrc` to mode 600; the
helper checks ownership and mode after login without reading its contents.
A process-local restrictive umask covers new ancillary files. Authentication
logs and exception details are suppressed; the helper prints no auth object,
password or token. A warning that the password could be echoed is treated as a
failure. Existing files are retained after a failed attempt for private review.

## Preparation evidence

Runtime:
`/data/muscat_data/jaguir26/project1_ucsc_phd_runtime/earthdata_access_20261207_r01/`

- `setup_earthdata_access.py`: frozen helper used by the command above;
- `preparation.json`: nonsecret preparation receipt and file identities;
- `pip_install_report.json`: resolved public package artifacts and hashes;
- `requirements-resolved.txt`: exact installed package versions;
- `installation.log`: package-install output; contains no login session.

Twelve offline tests cover private-terminal refusal, preservation of synthetic
existing netrc files, environment conflicts, symlinks, exact official login
arguments, hidden-password fallback refusal and redaction of simulated errors.
The tests use temporary synthetic fixtures and a mocked client; no real login
or credential-file access occurs.

```sh
python3 -m pytest -q tests/python/test_setup_earthdata_access.py
```

To prepare a separate fresh environment later:

```sh
/usr/bin/python3.11 scripts/setup_earthdata_access.py prepare --runtime-root /data/muscat_data/jaguir26/project1_ucsc_phd_runtime/earthdata_access_NEW
```

Existing runtime paths are never overwritten. Authentication success is still
pending and is distinct from permission to access any particular dataset.

## Bounded next access check after private login

After the account owner confirms completion, qualify only the nominated NASA
metadata/access endpoints first: a small fixed list, explicit response-size
caps and no numerical arrays or whole grids. Record requested endpoint,
nonsecret status, response identity and access outcome. Do not save request
Authorization headers, cookies, auth objects or service tokens in audit output.

An authenticated request succeeding would establish current account access.
It would not establish historical publication availability, recover an original
edition, select a weather recipe or authorize a model fit. Source/interval
qualification and the later approvals remain separate.
