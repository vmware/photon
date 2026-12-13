%global debug_package %{nil}

%global commit_shasum a662a6d

Summary:      Git extension for versioning large files
Name:         git-lfs
Version:      3.8.1
Release:      1%{?dist}
License:      MIT
URL:          https://github.com/git-lfs/git-lfs/archive/v%{version}.tar.gz
Group:        System Environment/Programming
Vendor:       VMware, Inc.
Distribution: Photon

Source0: https://github.com/git-lfs/git-lfs/releases/download/v%{version}/%{name}-vendor-v%{version}.tar.gz
%define sha512 %{name}=798e0a9b04698ad8c7b972de95badee43d4524ef4db72148f88ac904a992d3fc9aeded7157616fca6162164abff121b950b6130575e2e9eae179871755bc99b9

BuildRequires: go1.26
BuildRequires: which
BuildRequires: tar
BuildRequires: git

Requires: git

%description
Git LFS is a command line extension and specification for managing large files with Git

%prep
%autosetup -p1

%build
export GO_LDFLAGS="-X 'github.com/git-lfs/git-lfs/config.Vendor=VMware'"
export GIT_LFS_SHA=%{commit_shasum}
export VERSION=%{version}
export PREFIX=%{version}

%make_build

%install
install -D bin/git-lfs %{buildroot}%{_bindir}/git-lfs

%post
# The --skip-repo option prevents failure if / is a Git repository with existing
# non-git-lfs hooks.
git lfs install --skip-repo --system

%preun
# The --skip-repo option avoids mutating / if it is a Git repository. (Maybe the
# user wants to replace this package with a different installation.)
git lfs uninstall --skip-repo --system

%clean
rm -rf %{buildroot}

%files
%defattr(-,root,root,-)
%doc LICENSE.md README.md
%{_bindir}/git-lfs

%changelog
* Sun Dec 13 2026 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 3.8.1-1
- Upgrade to v3.8.1
* Tue Oct 20 2026 Alexey Makhalov <alexey.makhalov@broadcom.com> 3.2.0-11
- Bump version as a part of go upgrade
* Mon Nov 10 2025 Mukul Sikka <mukul.sikka@broadcom.com> 3.2.0-10
- Bump up as part of go upgrade
* Mon Jan 27 2025 Mukul Sikka <mukul.sikka@broadcom.com> 3.2.0-9
- Fix CVE-2024-53263
* Thu Sep 19 2024 Mukul Sikka <mukul.sikka@broadcom.com> 3.2.0-8
- Bump version as a part of go upgrade
* Fri Jul 12 2024 Mukul Sikka <mukul.sikka@broadcom.com> 3.2.0-7
- Bump version as a part of go upgrade
* Thu Jun 20 2024 Mukul Sikka <msikka@vmware.com> 3.2.0-6
- Bump version as a part of go upgrade
* Thu Apr 18 2024 Mukul Sikka <msikka@vmware.com> 3.2.0-5
- Bump version as a part of go upgrade
* Tue Nov 21 2023 Piyush Gupta <gpiyush@vmware.com> 3.2.0-4
- Bump up version to compile with new go
* Wed Oct 11 2023 Piyush Gupta <gpiyush@vmware.com> 3.2.0-3
- Bump up version to compile with new go
* Fri Aug 18 2023 Piyush Gupta <gpiyush@vmware.com> 3.2.0-2
- Bump up version to compile with new go
* Tue Jul 11 2023 Anmol Jain <anmolja@vmware.com> 3.2.0-1
- Version update
* Tue Jun 20 2023 Piyush Gupta <gpiyush@vmware.com> 2.12.0-20
- Bump up version to compile with new go
* Wed May 03 2023 Piyush Gupta <gpiyush@vmware.com> 2.12.0-19
- Bump up version to compile with new go
* Thu Mar 16 2023 Piyush Gupta <gpiyush@vmware.com> 2.12.0-18
- Bump up version to compile with new go
* Wed Feb 01 2023 Nitesh Kumar <kunitesh@vmware.com> 2.12.0-17
- Bump up version as a part of git upgrade to v2.35.6
* Tue Dec 20 2022 Piyush Gupta <gpiyush@vmware.com> 2.12.0-16
- Bump up version to compile with new go
* Sun Nov 13 2022 Piyush Gupta <gpiyush@vmware.com> 2.12.0-15
- Bump up version to compile with new go
* Wed Oct 26 2022 Piyush Gupta <gpiyush@vmware.com> 2.12.0-14
- Bump up version to compile with new go
* Thu Sep 15 2022 Piyush Gupta <gpiyush@vmware.com> 2.12.0-13
- Bump up version to compile with new go
* Fri Aug 19 2022 Piyush Gupta <gpiyush@vmware.com> 2.12.0-12
- Bump up version to compile with new go
* Tue Jul 12 2022 Piyush Gupta <gpiyush@vmware.com> 2.12.0-11
- Bump up version to compile with new go
*   Sat May 07 2022 Piyush Gupta <gpiyush@vmware.com> 2.12.0-10
-   Bump up version to compile with new go
*   Tue Feb 22 2022 Piyush Gupta <gpiyush@vmware.com> 2.12.0-9
-   Bump up version to compile with new go
*   Mon Jan 24 2022 Piyush Gupta <gpiyush@vmware.com> 2.12.0-8
-   Bump up version to compile with new go
*   Wed Oct 20 2021 Piyush Gupta <gpiyush@vmware.com> 2.12.0-7
-   Bump up version to compile with new go
*   Tue Oct 05 2021 Piyush Gupta <gpiyush@vmware.com> 2.12.0-6
-   Bump up version to compile with new go
*   Fri Jun 11 2021 Piyush Gupta <gpiyush@vmware.com> 2.12.0-5
-   Bump up version to compile with new go
*   Thu Mar 25 2021 Piyush Gupta<gpiyush@vmware.com> 2.12.0-4
-   Bump up version to compile with new go
*   Fri Feb 05 2021 Harinadh D <hdommaraju@vmware.com> 2.12.0-3
-   Bump up version to compile with new go
*   Fri Jan 15 2021 Piyush Gupta<gpiyush@vmware.com> 2.12.0-2
-   Bump up version to compile with new go
* Fri Sep 18 2020 Him Kalyan Bordoloi <bordoloih@vmware.com>  2.12.0-1
- Initial release.
