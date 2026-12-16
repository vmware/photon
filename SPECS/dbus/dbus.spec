%global build_if %{photon_subrelease} >= 92

Summary:        DBus message bus
Name:           dbus
Version:        1.16.6
Release:        2%{?dist}
URL:            http://www.freedesktop.org/wiki/Software/dbus
Group:          Applications/File
Vendor:         VMware, Inc.
Distribution:   Photon

Source0: http://dbus.freedesktop.org/releases/dbus/%{name}-%{version}.tar.xz

Source1: license.txt
%include %{SOURCE1}

Source2: %{name}.sysusers

BuildRequires:  expat-devel
BuildRequires:  systemd-devel
BuildRequires:  systemd-rpm-macros
BuildRequires:  xz-devel
BuildRequires:  meson
BuildRequires:  libselinux-devel

Requires:       expat
Requires:       systemd-libs
Requires:       xz
Requires:       systemd-rpm-macros
Requires:       libselinux
Requires:       %{name}-libs = %{version}-%{release}
Requires(pre):  shadow

%description
The dbus package contains dbus.

%package        libs
Summary:        Libraries for accessing D-BUS
Conflicts:      %{name} < 1.15.4-8

%description    libs
This package contains lowlevel libraries for accessing D-BUS.

%package        devel
Summary:        Header and development files
Requires:       %{name} = %{version}-%{release}
Requires:       expat-devel

%description    devel
It contains the libraries and header files to create applications

%package        user-session
Summary:        simple interprocess messaging system (systemd --user integration)

Requires:       %{name} = %{version}-%{release}

%description    user-session
simple interprocess messaging system (systemd --user integration)

%prep
%autosetup -p1

%build
CONFIG_OPTIONS=(
  -Ddoxygen_docs=disabled
  -Dducktype_docs=disabled
  -Dxml_docs=disabled
  -Dqt_help=disabled
  -Dlibaudit=disabled
  -Dapparmor=disabled
  -Dkqueue=disabled
  -Dlaunchd=disabled
  -Dx11_autolaunch=disabled
  -Dselinux=enabled
  -Dsystem_socket=%{_rundir}/%{name}/system_bus_socket
  -Ddbus_user=%{name}
  -Duser_session=true
  --libexecdir=%{_libexecdir}/%{name}-1
)

%{meson} "${CONFIG_OPTIONS[@]}"

%{meson_build}

%install
%{meson_install}

rm %{buildroot}%{_userunitdir}/sockets.target.wants/%{name}.socket

install -p -D -m 0644 %{SOURCE2} %{buildroot}%{_sysusersdir}/%{name}.conf

%if 0%{?with_check}
%check
%meson_test
%endif

%pre
%sysusers_create_compat %{SOURCE2}

%post
%systemd_post %{name}.socket
%systemd_post %{name}.service

%preun
%systemd_preun %{name}.socket
%systemd_postun %{name}.service

%postun
%systemd_postun %{name}.socket
%systemd_postun %{name}.service

%files
%defattr(-,root,root)
%{_sysconfdir}/%{name}-1
%{_bindir}/*
%{_tmpfilesdir}/%{name}.conf
%{_unitdir}/*
%{_libexecdir}/*
%{_datadir}/%{name}-1
%{_sysusersdir}/%{name}.conf

%files libs
%defattr(-,root,root)
%{_libdir}/libdbus-1.so.*

%files devel
%defattr(-,root,root)
%{_docdir}/*
%{_includedir}/*
%{_datadir}/xml/%{name}-1
%{_libdir}/cmake/DBus1
%dir %{_libdir}/%{name}-1.0
%{_libdir}/%{name}-1.0/include/
%{_libdir}/pkgconfig/*.pc
%{_libdir}/*.so

%files user-session
%defattr(-,root,root)
%{_userunitdir}/%{name}.service
%{_userunitdir}/%{name}.socket

%changelog
* Wed Dec 16 2026 Alexey Makhalov <alexey.makhalov@broadcom.com> 1.16.6-2
- Enable selinux support (92+)
* Tue Dec 15 2026 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 1.16.6-1
- Upgrade to v1.16.6
* Mon Nov 23 2026 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 1.16.4-1
- Upgrade to v1.16.4
* Wed Nov 11 2026 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 1.16.2-4
- Fix CVE-2026-120749
* Thu May 14 2026 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 1.16.2-3
- Build for subrelease >= 91
* Tue Feb 24 2026 Oliver Kurth <oliver.kurth@broadcom.com> 1.16.2-2
- Add missing shadow dependency for user creation
* Thu Jan 22 2026 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 1.16.2-1
- Upgrade to v1.16.2
* Mon Oct 20 2025 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 1.15.4-8
- Introduce libs subpackage
* Wed Apr 09 2025 Guruswamy Basavaiah <guruswamy.basavaiah@broadcom.com> 1.15.4-7
- Version bump for expat upgrade
* Wed Dec 11 2024 Guruswamy Basavaiah <guruswamy.basavaiah@broadcom.com> 1.15.4-6
- Release bump for SRP compliance
* Fri Nov 08 2024 Brennan Lamoreaux <brennan.lamoreaux@broadcom.com> 1.15.4-5
- Remove standalone license exceptions
* Tue Nov 05 2024 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 1.15.4-4
- Release bump for SRP compliance
* Mon Feb 12 2024 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 1.15.4-3
- Fix CVE-2023-34969
* Tue Mar 14 2023 Shreenidhi Shedi <sshedi@vmware.com> 1.15.4-2
- Enable user-session config flag
* Thu Feb 16 2023 Susant Sahani <ssahani@vmware.com> 1.15.4-1
- Version bump
* Thu Jan 19 2023 Shreenidhi Shedi <sshedi@vmware.com> 1.15.2-3
- Add dbus-user-session sub package, needed by rootless containers
* Fri Dec 23 2022 Oliver Kurth <okurth@vmware.com> 1.15.2-2
- bump version as part of xz upgrade
* Tue Nov 01 2022 Susant Sahani <ssahani@vmware.com> 1.15.2-1
- Version bump
* Sat Oct 01 2022 Susant Sahani <ssahani@vmware.com> 1.15.0-1
- Version bump
* Sun Aug 07 2022 Shreenidhi Shedi <sshedi@vmware.com> 1.14.0-2
- Remove .la files
* Mon Apr 18 2022 Gerrit Photon <photon-checkins@vmware.com> 1.14.0-1
- Automatic Version Bump
* Thu Jan 13 2022 Susant Sahani <ssahani@vmware.com> 1.13.20-1
- Update to 1.13.20
* Mon Jun 22 2020 Gerrit Photon <photon-checkins@vmware.com> 1.13.18-1
- Automatic Version Bump
* Wed May 06 2020 Susant Sahani <ssahani@vmware.com> 1.13.14-1
- Update to 1.13.14
* Thu Nov 15 2018 Alexey Makhalov <amakhalov@vmware.com> 1.13.6-2
- Cross compilation support
* Mon Sep 10 2018 Ajay Kaher <akaher@vmware.com> 1.13.6-1
- Update to 1.13.6
* Fri Apr 21 2017 Bo Gan <ganb@vmware.com> 1.11.12-1
- Update to 1.11.12
* Tue Dec 20 2016 Xiaolin Li <xiaolinl@vmware.com> 1.8.8-8
- Move all header files to devel subpackage.
* Fri Nov 18 2016 Anish Swaminathan <anishs@vmware.com>  1.8.8-7
- Change systemd dependency
* Wed Oct 05 2016 ChangLee <changlee@vmware.com> 1.8.8-6
- Modified %check
* Tue May 24 2016 Priyesh Padmavilasom <ppadmavilasom@vmware.com> 1.8.8-5
- GA - Bump release of all rpms
* Tue Sep 22 2015 Harish Udaiya Kumar <hudaiyakumar@vmware.com> 1.8.8-4
- Created devel sub-package
* Thu Jun 25 2015 Sharath George <sharathg@vmware.com> 1.8.8-3
- Remove debug files.
* Mon May 18 2015 Touseef Liaqat <tliaqat@vmware.com> 1.8.8-2
- Update according to UsrMove.
* Sun Apr 06 2014 Sharath George <sharathg@vmware.com> 1.8.8
- Initial build. First version
