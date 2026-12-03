%global build_if %{photon_subrelease} >= 93

Summary:        Programmable completion for Bash
Name:           bash-completion
Version:        2.17.0
Release:        5%{?dist}
URL:            https://github.com/scop/bash-completion
Group:          Applications/System
Vendor:         VMware, Inc.
Distribution:   Photon

BuildArch: noarch

Source0: https://github.com/scop/bash-completion/releases/download/%{version}/%{name}-%{version}.tar.xz

Source1: license.txt
%include %{SOURCE1}

BuildRequires: automake
BuildRequires: make

%if 0%{?with_check}
BuildRequires: python3-pytest
BuildRequires: python3-pexpect
%endif

Requires: bash

Conflicts: bash < 5.2-9

%description
%{name} is a collection of shell functions that take advantage
of the programmable completion feature of bash.

%package devel
Summary: Development files for %{name}
Requires: %{name} =  %{version}-%{release}

%description devel
This package contains development files for %{name}.

%prep
%autosetup -p1

%build
autoreconf -vif
%configure
%make_build

%install
%make_install %{?_smp_mflags}

rm %{buildroot}%{_datadir}/%{name}/completions/{cowsay,cowthink} \
   %{buildroot}%{_datadir}/%{name}/completions/makepkg \
   %{buildroot}%{_datadir}/%{name}/completions/prelink \
   %{buildroot}%{_datadir}/%{name}/completions/javaws \
   %{buildroot}%{_datadir}/%{name}/completions/interdiff

%if 0%{?with_check}
%check
%make_build check
%endif

%clean
rm -rf %{buildroot}/*

%files
%defattr(-,root,root)
%config(noreplace) %{_sysconfdir}/profile.d/bash_completion.sh
%{_sysconfdir}/bash_completion.d/000_bash_completion_compat.bash
%{_datadir}/%{name}/

%files devel
%defattr(-,root,root)
%{_datadir}/cmake/
%{_datadir}/pkgconfig/%{name}.pc

%changelog
* Thu Dec 03 2026 Vamsi Krishna Brahmajosyula <vamsi-krishna.brahmajosyula@broadcom.com> 2.17.0-5
- Bump release to sort above SPECS/92 2.17.0-4.1
- Sync license.txt with SPECS/92 (add Autoconf exceptions to SPDX expression)
* Thu Nov 19 2026 Brennan Lamoreaux <brennan.lamoreaux@broadcom.com> 2.17.0-4
- Build for subrelease >= 93
- Don't package interdiff completions
* Wed May 13 2026 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 2.17.0-3
- Build for subrelease >= 91
* Tue Mar 10 2026 Alexey Makhalov <alexey.makhalov@broadcom.com> 2.17.0-2
- Add missing build_if
* Thu Mar 05 2026 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 2.17.0-1
- Upgrade to v2.17.0
* Wed Mar 04 2026 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 2.15.0-2
- Move license to license.txt
* Tue Sep 23 2025 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 2.15.0-1
- Initial version.
