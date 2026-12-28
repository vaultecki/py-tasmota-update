# Third-party licenses

tasmota-update itself is licensed under the [Apache License 2.0](LICENSE). The binary packages
bundle the components below. Their complete license texts are collected at build time by
[packaging/collect_licenses.py](packaging/collect_licenses.py) and shipped as
`THIRD_PARTY_LICENSES.txt`:

- Windows: in the archive, next to the executable
- Flatpak: in `/app/share/licenses/io.github.vaultecki.py_tasmota_update/`

| Component | License (SPDX) | Windows | Flatpak |
| --- | --- | --- | --- |
| [Python](https://www.python.org/) | PSF-2.0 | yes | yes |
| [Tcl/Tk](https://www.tcl-lang.org/) | TCL | yes | yes |
| [requests](https://pypi.org/project/requests/) | Apache-2.0 | yes | yes |
| [urllib3](https://pypi.org/project/urllib3/) | MIT | yes | yes |
| [charset-normalizer](https://pypi.org/project/charset-normalizer/) | MIT | yes | yes |
| [idna](https://pypi.org/project/idna/) | BSD-3-Clause | yes | yes |
| [certifi](https://pypi.org/project/certifi/) | MPL-2.0 | yes | yes |
| [PyNaCl](https://pypi.org/project/PyNaCl/) | Apache-2.0 | yes | yes |
| [libsodium](https://libsodium.org/) (part of PyNaCl) | ISC | yes | yes |
| [cffi](https://pypi.org/project/cffi/) | MIT-0 | yes | yes |
| [libffi](https://github.com/libffi/libffi) (part of cffi and Python) | MIT | yes | yes |
| [pycparser](https://pypi.org/project/pycparser/) | BSD-3-Clause | yes | yes |
| [PyInstaller](https://pyinstaller.org/) bootloader | GPL-2.0-or-later WITH Bootloader-exception | yes | no |

Python in turn incorporates further software such as expat and libmpdec, and on Windows also ships
OpenSSL, bzip2 and the Microsoft C runtime. Their licenses are part of the collected texts as well.
The Flatpak uses the libraries of the `org.freedesktop.Platform` runtime, which is distributed
separately under its own licenses.

The PyInstaller bootloader exception permits distributing the bundled application under any
license. PyInstaller itself and the development tools are not part of the packages.
