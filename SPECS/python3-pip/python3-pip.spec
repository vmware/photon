%global build_if %{photon_subrelease} >= 91

%define srcname             pip
%define python_wheel_dir    %{_datadir}/python-wheels
%define python_wheel_name   %{srcname}-%{version}-py3-none-any.whl

Summary:        The PyPA recommended tool for installing Python packages.
Name:           python3-pip
# if you make any security fix in this package, package the whl files
# python3.spec without miss
Version:        26.3.1
Release:        1%{?dist}
Group:          Development/Languages/Python
Vendor:         VMware, Inc.
Distribution:   Photon
Url:            https://pypi.org/project/pip/

Source0: https://github.com/pypa/pip/archive/refs/tags/%{version}.tar.gz#/%{srcname}-%{version}.tar.gz

Source1: license.txt
%include %{SOURCE1}

Source2: %{srcname}.conf

Patch0: dummy-certifi.patch
Patch1: exclude-None-versioned-packages.patch

BuildRequires:  python3-devel
BuildRequires:  python3-setuptools
BuildRequires:  python3-xml
BuildRequires:  ca-certificates
BuildRequires:  python3-flit-core

Requires:       python3
Requires:       python3-setuptools
Requires:       python3-xml
Requires:       %{name}-wheel = %{version}-%{release}

BuildArch:      noarch

%description
Pip is the package installer for Python.
You can use pip to install packages from the Python Package Index and
other indexes.

%package        wheel
Summary:        The pip wheel
Requires:       ca-certificates

%description wheel
A Python wheel of pip to use with venv.

%prep
%autosetup -p1 -n %{srcname}-%{version}

%build
export PYTHONPATH=./src/
%{pyproject_wheel}

%install
export PYTHONPATH=./src/
%pyproject_install -- --ignore-installed --no-cache-dir  --find-links pyproject-wheeldir 'pip==%{version}'

find %{buildroot}%{python3_sitelib} -name '*.exe' | xargs rm -vf

mkdir -p %{buildroot}%{python_wheel_dir}
install -p pyproject-wheeldir/%{python_wheel_name} -t %{buildroot}%{python_wheel_dir}

install -D -m 644 %{SOURCE2} %{buildroot}%{_sysconfdir}/%{srcname}.conf

%check
%{py3_test}

%clean
rm -rf %{buildroot}

%files
%defattr(-,root,root,755)
%{python3_sitelib}/*
%{_bindir}/pip*
%config(noreplace) %{_sysconfdir}/%{srcname}.conf

%files wheel
%defattr(-,root,root,755)
%dir %{python_wheel_dir}
%{python_wheel_dir}/%{python_wheel_name}

%changelog
* Tue Dec 22 2026 Vamsi Krishna Brahmajosyula <vamsi-krishna.brahmajosyula@broadcom.com> 26.3.1-1
- Upgrade to 26.3.1, vendored urllib3 2.8.0 and msgpack 1.2.4
- Fixes CVE-2026-97687, CVE-2026-97689 (vendored urllib3), CVE-2026-114613 (vendored msgpack)
* Thu Oct 29 2026 Prashant Singh Chauhan <prashant.singh-chauhan@broadcom.com> 26.2.2-1
- Upgrade to 26.2.2
* Mon Aug 17 2026 Prashant Singh Chauhan <prashant.singh-chauhan@broadcom.com> 26.2.1-1
- Upgrade to 26.2.1
* Wed Jun 17 2026 Prashant S Chauhan <prashant.singh-chauhan@broadcom.com> 26.1.1-2
- Fix CVE-2026-44432 in vendor/urllib3
* Thu May 21 2026 Prashant S Chauhan <prashant.singh-chauhan@broadcom.com> 26.1.1-1
- Upgrade to 26.1.1
* Fri May 15 2026 Vamsi Krishna Brahmajosyula <vamsi-krishna.brahmajosyula@broadcom.com> 25.3-2
- Extended to build for subrelease 91 and above
* Wed Mar 18 2026 Prashant S Chauhan <prashant.singh-chauhan@broadcom.com> 25.3-1
- Update to 25.3, as part of python3 upgrade
* Wed Nov 19 2025 Mukul Sikka <mukul.sikka@broadcom.com> 24.3.1-5
- Fix CVE-2025-50181
* Wed Nov 19 2025 Mukul Sikka <mukul.sikka@broadcom.com> 24.3.1-4
- Fix CVE-2024-47081
* Tue Feb 25 2025 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 24.3.1-3
- Fix license
* Sat Feb 22 2025 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 24.3.1-2
- Handle none versioned packages during pip3 list
- Disable pip version checking
* Wed Jan 22 2025 Prashant S Chauhan <prashant.singh-chauhan@broadcom.com> 24.3.1-1
- Update pip to 24.3.1, fixes vendor package requests CVE-2024-35195
* Wed Dec 11 2024 Prashant S Chauhan <prashant.singh-chauhan@broadcom.com> 24.0-2
- Release bump for SRP compliance
* Thu Jul 25 2024 Tapas Kundu <tapas.kundu@broadom.com> 24.0-1
- Update to 24.0
* Wed Feb 28 2024 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 23.3.2-1
- Initial addition. Seperated from python3 spec.
