%global build_if %{photon_subrelease} <= 90

Summary:        Data validation using Python type hinting
Name:           python3-pydantic
Version:        1.10.1
Release:        3.1.2%{?dist}
Group:          Development/Tools
Vendor:         VMware, Inc.
Distribution:   Photon
URL:            https://pypi.org/project/pydantic

BuildArch:      noarch

Source0:        https://files.pythonhosted.org/packages/d5/eb/d5ee9e58b2a4608c320fc72e5d471ba0cd949e8ef6f2689d30d1bd782d9f/pydantic-1.10.1.tar.gz

Source1: license.txt
%include %{SOURCE1}

Patch0: CVE-2024-3772.patch
Patch1: CVE-2026-133276.patch
Patch2: CVE-2026-133421.patch

BuildRequires:  python3-devel
BuildRequires:  python3-setuptools
%if 0%{?with_check}
BuildRequires:  python3-pip
BuildRequires:  python3-typing-extensions
BuildRequires:  python3-pytest
%endif

Requires:       python3-email-validator
Requires:       python3-ujson
Requires:       python3-typing-extensions

%description
Data validation and settings management using python type hinting.

%prep
%autosetup -p1 -n pydantic-%{version}
# Remove bundled egg-info
rm -rf pydantic.egg-info

%build
%py3_build

%install
%py3_install

%if 0%{?with_check}
%check
pip3 install pytest-mock
%pytest -v -k "not test_partial_legacy_typeddict"
%endif

%clean
rm -rf %{buildroot}

%files
%defattr(-,root,root)
%license LICENSE
%doc README.md
%{python3_sitelib}/pydantic
%{python3_sitelib}/pydantic-%{version}-py%{python3_version}.egg-info

%changelog
* Fri Nov 27 2026 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 1.10.1-3.1.2
- Fix CVE-2026-133276, CVE-2026-133421
* Fri May 15 2026 Vamsi Krishna Brahmajosyula <vamsi-krishna.brahmajosyula@broadcom.com> 1.10.1-3.1.1
- Adjusted to build for subrelease 90
* Wed Mar 18 2026 Prashant S Chauhan <prashant.singh-chauhan@broadcom.com> 1.10.1-3.1
- Bump after moving to SPECS/91
* Tue Apr 22 2025 Prashant S Chauhan <prashant.singh-chauhan@broadcom.com> 1.10.1-3
- Fix CVE-2024-3772
* Wed Dec 11 2024 Prashant S Chauhan <prashant.singh-chauhan@broadcom.com> 1.10.1-2
- Release bump for SRP compliance
* Wed Oct 12 2022 Nitesh Kumar <kunitesh@vmware.com> 1.10.1-1
- Initial version
