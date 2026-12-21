%global build_if %{photon_subrelease} >= 91

%define network_required 1
%global debug_package   %{nil}
%define plugins_dir     %{_libexecdir}/docker/cli-plugins

Name:           docker-compose
Version:        5.8.1
Release:        1%{?dist}
Summary:        Multi-container orchestration for Docker
Group:          Application/File
Vendor:         VMware, Inc.
Distribution:   Photon
URL:            https://github.com/docker/compose

Source0:        https://github.com/docker/compose/archive/refs/tags/v%{version}.tar.gz#/%{name}-%{version}.tar.gz

Source1: license.txt
%include %{SOURCE1}

BuildRequires:  go
BuildRequires:  ca-certificates

%description
Docker Compose (V2) plugin for the Docker CLI.

This plugin provides the 'docker compose' subcommand.

The binary can also be run standalone as a direct replacement for
Docker Compose V1 ('docker-compose').

%prep
%autosetup -n compose-%{version}

%build
%make_build VERSION=%{version} build

%install
install -D -p -m 0755 ./bin/build/%{name} %{buildroot}%{_bindir}/%{name}

mkdir -p %{buildroot}%{plugins_dir}
ln -srv %{buildroot}%{_bindir}/%{name} %{buildroot}%{plugins_dir}/

for f in LICENSE NOTICE README.md; do
    install -D -p -m 0644 "$f" "%{name}-docs/$f"
done

%check
ver="$(%{buildroot}%{_bindir}/%{name} docker-cli-plugin-metadata | awk '{ gsub(/[",:]/,"")}; $1 == "Version" { print $2 }')"; \
    test "$ver" = %{version} && echo "PASS: %{name} version OK" || (echo "FAIL: %{name} version ($ver) did not match" && exit 1)

%clean
rm -rf %{buildroot}

%files
%defattr(-,root,root,-)
%doc %{name}-docs/*
%{_bindir}/%{name}
%{plugins_dir}/%{name}

%changelog
* Mon Dec 21 2026 Vamsi Krishna Brahmajosyula <vamsi-krishna.brahmajosyula@broadcom.com> 5.8.1-1
- Upgrade to v5.8.1
* Tue Oct 20 2026 Alexey Makhalov <alexey.makhalov@broadcom.com> 5.5.1-2
- Bump version as a part of go upgrade
* Thu Sep 10 2026 Guruswamy Basavaiah <guruswamy.basavaiah@broadcom.com> 5.5.1-1
- Upgrade to v5.5.1
* Fri May 22 2026 Mukul Sikka <mukul.sikka@broadcom.com> 5.1.4-1
- Upgrade to v5.1.4
- CVE-2026-33186 included upstream
* Wed Mar 25 2026 Mukul Sikka <mukul.sikka@broadcom.com> 2.40.3-3
- Fix CVE-2026-33186
* Wed Feb 04 2026 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 2.40.3-2
- Bump version as a part of go upgrade
* Wed Dec 24 2025 Harinadh Dommaraju <Harinadh.Dommaraju@broadcom.com> 2.40.3-1
- Fix second level CVE-2025-22869
* Wed Nov 05 2025 Mukul Sikka <mukul.sikka@broadcom.com> 2.33.1-3
- Fix CVE-2025-62725
* Sat Jul 12 2025 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 2.33.1-2
- Bump version as a part of go upgrade
* Tue Mar 04 2025 Mukul Sikka <mukul.sikka@broadcom.com> 2.33.1-1
- Upgrade to 2.33.1
* Fri Jan 10 2025 Vamsi Krishna Brahmajosyula <vamsi-krishna.brahmajosyula@broadcom.com> 2.20.2-12
- Fix go input dependencies which have Capital letters in name.
* Wed Jan 08 2025 Vamsi Krishna Brahmajosyula <vamsi-krishna.brahmajosyula@broadcom.com> 2.20.2-11
- Release bump for network_required packages
* Wed Dec 11 2024 Guruswamy Basavaiah <guruswamy.basavaiah@broadcom.com> 2.20.2-10
- Release bump for SRP compliance
* Fri Oct 25 2024 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 2.20.2-9
- Create a sym link to make `docker compose` work.
* Thu Sep 19 2024 Mukul Sikka <mukul.sikka@broadcom.com> 2.20.2-8
- Bump version as a part of go upgrade
* Fri Jul 12 2024 Mukul Sikka <mukul.sikka@broadcom.com> 2.20.2-7
- Bump version as a part of go upgrade
* Thu Jun 20 2024 Mukul Sikka <msikka@vmware.com> 2.20.2-6
- Bump version as a part of go upgrade
* Thu Feb 22 2024 Mukul Sikka <msikka@vmware.com> 2.20.2-5
- Bump version as a part of go upgrade
* Tue Nov 21 2023 Piyush Gupta <gpiyush@vmware.com> 2.20.2-4
- Bump up version to compile with new go
* Wed Oct 11 2023 Piyush Gupta <gpiyush@vmware.com> 2.20.2-3
- Bump up version to compile with new go
* Mon Sep 18 2023 Piyush Gupta <gpiyush@vmware.com> 2.20.2-2
- Bump up version to compile with new go
* Mon Jul 17 2023 Piyush Gupta <gpiyush@vmware.com> 2.20.2-1
- Upgrade to 2.20.2.
* Fri Jun 23 2023 Piyush Gupta <gpiyush@vmware.com> 2.19.0-1
- Upgrade to v2.19.0.
* Thu Jun 22 2023 Piyush Gupta <gpiyush@vmware.com> 2.14.0-4
- Bump up version to compile with new go
* Wed May 03 2023 Piyush Gupta <gpiyush@vmware.com> 2.14.0-3
- Bump up version to compile with new go
* Thu Mar 09 2023 Piyush Gupta <gpiyush@vmware.com> 2.14.0-2
- Bump up version to compile with new go
* Tue Dec 13 2022 Gerrit Photon <photon-checkins@vmware.com> 2.14.0-1
- Automatic Version Bump
* Mon Nov 21 2022 Piyush Gupta <gpiyush@vmware.com> 2.12.2-2
- Bump up version to compile with new go
* Wed Nov 2 2022 Gerrit Photon <photon-checkins@vmware.com> 2.12.2-1
- Automatic Version Bump
* Wed Oct 26 2022 Piyush Gupta <gpiyush@vmware.com> 2.11.0-2
- Bump up version to compile with new go
* Mon Sep 19 2022 Mukul Sikka <msikka@vmware.com> 2.11.0-1
- Initial Build
