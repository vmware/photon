%global build_if %{photon_subrelease} >= 91

Summary:        Photon upgrade scripts
Name:           photon-upgrade
Version:        1.1
Release:        18%{?dist}
Group:          System Environment/Base
URL:            https://vmware.github.io/photon
Vendor:         VMware, Inc.
Distribution:   Photon

BuildArch:      noarch

Source0:        photon-upgrade.sh
Source1:        constants.sh
Source2:        ph5-to-ph6-upgrade.sh
Source3:        utils.sh
Source4:        common.sh
Source5:        ph5-deprecated-pkgs.txt

Source6: license.txt
%include %{SOURCE6}

Source7:       %{name}-completion.sh

Requires:       rpm
Requires:       tdnf
Requires:       gawk
Requires:       sed
Requires:       (coreutils or coreutils-selinux)
Requires:       photon-release
Requires:       findutils
Requires:       util-linux

%description
Provides functionalities to upgrade Photon OS 5.0 to newer release and
update installed packages to the latest available versions in 5.0.

%prep

%build

%install
mkdir -p %{buildroot}%{_bindir} %{buildroot}%{_libdir}/%{name}
install -m550 %{SOURCE0} %{buildroot}%{_bindir}
install -m440 %{SOURCE1} %{buildroot}%{_libdir}/%{name}
install -m440 %{SOURCE2} %{buildroot}%{_libdir}/%{name}
install -m440 %{SOURCE3} %{buildroot}%{_libdir}/%{name}
install -m440 %{SOURCE4} %{buildroot}%{_libdir}/%{name}
install -m440 %{SOURCE5} %{buildroot}%{_libdir}/%{name}
install -D -m 644 %{SOURCE7} %{buildroot}%{_datadir}/bash-completion/completions/%{name}

%clean
rm -rf %{buildroot}

%files
%defattr(-,root,root,-)
%{_bindir}/*
%{_libdir}/*
%{_datadir}/bash-completion/completions/%{name}
%ghost %dir %{_sharedstatedir}/%{name}

%changelog
* Sat Dec 12 2026 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 1.1-18
- Optimize rebuilddb calls, rebuild db only when needed
* Mon Nov 30 2026 Dweep Advani <dweep.advani@broadcom.com> 1.1-17
- Support resumability in update_os() and updated for package changes in 5.0
* Wed Nov 04 2026 Vamsi Krishna Brahmajosyula <vamsi-krishna.brahmajosyula@broadcom.com> 1.1-16
- extend release to 91
* Tue Oct 20 2026 Dweep Advani <dweep.advani@broadcom.com> 1.1-15
- Do not report errors for --rm-pkgs-pre pkgs and deprecated drpm while updating package management
* Mon Oct 12 2026 Dweep Advani <dweep.advani@broadcom.com> 1.1-14
- Fix --precheck-only issue of missing reporting error encountered in updating solv
- Remove --rm-pkgs-pre named packages before updating package managment software in update_os
* Tue Sep 15 2026 Dweep Advani <dweep.advani@broadcom.com> 1.1-13
- Support --precheck-only option during OS update
* Thu Sep 10 2026 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 1.1-12
- Add python3-configobj to deprecated package list
* Fri Sep 04 2026 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 1.1-11
- Add perl-WWW-Curl, rpcsvc-proto to deprecated package list
* Mon Aug 31 2026 Dweep Advani <dweep.advani@broadcom.com> 1.1-10
- Fix issue of dhcp-libs and python3-asn1crypto being left over after upgrade
* Mon Aug 17 2026 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 1.1-9
- Update deprecated packages list
* Tue Jul 07 2026 Dweep Advani <dweep.advani@broadcom.com> 1.1-8
- Handle deprecated unzip and zip packages
* Tue Jun 30 2026 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 1.1-7
- Pass package arrays correctly to erase_pkgs() by using '*' array
  expansion for replaced and unsupported package removal.
* Thu Jun 25 2026 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 1.1-6
- Use distro-sync instead of update for os update
- Remove obsolete packages post upgrade
* Wed Jun 24 2026 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 1.1-5
- Quote erase_pkgs args
* Tue Jun 23 2026 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 1.1-4
- Add option to retain deprecated packages during development phase
* Fri Jun 19 2026 Dweep Advani <dweep.advani@broadcom.com> 1.1-3
- Update further package changes
* Wed Jun 17 2026 Dweep Advani <dweep.advani@broadcom.com> 1.1-2
- Include appliance rpms in --install-all
* Tue Jun 09 2026 Dweep Advani <dweep.advani@broadcom.com> 1.1-1
- Support latest 5.0 package changes
* Fri Dec 12 2025 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 1.0-9
- Add bash completion script
* Thu Dec 04 2025 Dweep Advani <dweep.advani@broadcom.com> 1.0-8
- Avoid removing deprecated packages during update of OS to avoid any side effects
* Mon Dec 01 2025 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 1.0-7
- Validate install_all_from repo return value
- Remove replacement package mapping for package updates in same OS version
* Fri Nov 14 2025 Dweep Advani <dweep.advani@broadcom.com> 1.0-6
- Deprecated and replaced packages update
* Wed Dec 11 2024 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 1.0-5
- Release bump for SRP compliance
* Tue Oct 22 2024 Dweep Advani <dweep.advani@broadcom.com> 1.0-4
- Removes validation of repo while updating OS packages
* Fri Jan 12 2024 Dweep Advani <dweep.advani@broadcom.com> 1.0-3
- Enhancements of backup/restore configs, prechecks, logging
* Thu Sep 28 2023 Shreenidhi Shedi <sshedi@vmware.com> 1.0-2
- Reordering service configuration resetting and enhancing pre upgrade package error reporting
* Thu Jun 08 2023 Dweep Advani <dadvani@vmware.com> 1.0-1
- Initial photon-upgrade package for Photon OS 5.0
