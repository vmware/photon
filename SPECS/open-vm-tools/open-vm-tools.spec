%global build_if %{photon_subrelease} >= 91

%global gosc_scripts    gosc-scripts
%define gosc_ver        1.3.2

Summary:        Usermode tools for VMware virts
Name:           open-vm-tools
Version:        13.1.10
Release:        1%{?dist}
URL:            https://github.com/vmware/open-vm-tools
Group:          Applications/System
Vendor:         VMware, Inc.
Distribution:   Photon

Source0: https://github.com/vmware/open-vm-tools/archive/%{name}-stable-%{version}.tar.gz

Source1: https://gitlab.eng.vmware.com/photon-gosc/gosc-scripts/-/archive/%{gosc_ver}/gosc-scripts-%{gosc_ver}.tar.gz

Source2: vmtoolsd.service
Source3: vgauthd.service

Source4: license.txt
%include %{SOURCE4}

# If patch is taken from open-vm-tools repo, prefix it with 'ovt-'
# If patch is taken from gosc-scripts repo, prefix it with 'gosc-'
Patch0: ovt-linux-deployment.patch
Patch1: gosc-root-password-update.patch
Patch2: gosc-change-order-of-args-to-cloud-init-in-Ph4-and-above.patch

%if 0%{?photon_subrelease} >= 91
Patch3: ovt-Fix-build-for-newer-glibc.patch
%endif

BuildRequires: glib-devel
BuildRequires: libxml2-devel
BuildRequires: xmlsec1-devel
BuildRequires: libltdl-devel
BuildRequires: libmspack-devel
BuildRequires: Linux-PAM-devel
BuildRequires: openssl-devel
BuildRequires: procps-ng-devel
BuildRequires: fuse3-devel
BuildRequires: systemd-devel
BuildRequires: rpcgen
BuildRequires: libtirpc-devel

Requires: (hostname or net-tools)
Requires: fuse3
Requires: libmspack
Requires: openssl
Requires: libstdc++
Requires: xmlsec1 >= 1.2.32
Requires: which
Requires: %{name}-vmtoolsd-bin = %{version}-%{release}
Requires: %{name}-libvmtools = %{version}-%{release}
Requires: %{name}-vmsvc-libguestInfo = %{version}-%{release}
Requires: %{name}-vmsvc-libtimeSync = %{version}-%{release}

%ifarch x86_64
Requires: systemd
%endif

%ifarch aarch64
Requires: systemd >= 239-23
%endif

%description
VMware virtualization user mode tools

%package        devel
Summary:        Header and development files for %{name}
Requires:       %{name} = %{version}-%{release}

%description    devel
It contains the libraries and header files to create applications.

%package        sdmp
Summary:        Service Discovery plugin for %{name}
Requires:       %{name} = %{version}-%{release}

%description    sdmp
The "%{name}-sdmp" package contains a plugin for Service Discovery.

%package        gosc
Summary:        GOSC scripts
Requires:       cloud-init >= 24.1.4-1
Requires:       %{name} = %{version}-%{release}

%description    gosc
GOSC scripts

%package        vmtoolsd-bin
Summary:        vmtoolsd binary
Requires:       e2fsprogs-libs
Requires:       glib
Requires:       glibc-libs
Requires:       krb5
Requires:       libffi
Requires:       libgcc
Requires:       libtirpc
Requires:       libxcrypt
Requires:       pcre2-libs
Requires:       %{name}-libvmtools = %{version}-%{release}

Conflicts:      %{name} < 13.0.0-9

%description    vmtoolsd-bin
%{summary}

%package        libvmtools
Summary:        vmtools shared libraries
Requires:       libtirpc
Requires:       libxcrypt
Requires:       glibc-libs
Requires:       glib
Requires:       libgcc
Requires:       krb5
Requires:       pcre2-libs

Conflicts:      %{name} < 13.0.0-9

%description    libvmtools
%{summary}

%package        vmsvc-libguestInfo
Summary:        vmsvc-libguestInfo plugin library
Requires:       e2fsprogs-libs
Requires:       glib
Requires:       glibc-libs
Requires:       krb5
Requires:       libffi
Requires:       libgcc
Requires:       libtirpc
Requires:       libxcrypt
Requires:       pcre2-libs
Requires:       %{name}-libvmtools = %{version}-%{release}

Conflicts:      %{name} < 13.0.0-9

%description    vmsvc-libguestInfo
%{summary}

%package        vmsvc-libtimeSync
Summary:        vmsvc-libtimeSync plugin library
Requires:       e2fsprogs-libs
Requires:       glib
Requires:       glibc-libs
Requires:       krb5
Requires:       libffi
Requires:       libgcc
Requires:       libtirpc
Requires:       libxcrypt
Requires:       pcre2-libs
Requires:       %{name}-libvmtools = %{version}-%{release}

Conflicts:      %{name} < 13.0.0-9

%description    vmsvc-libtimeSync
%{summary}

%prep
%autosetup -n %{name}-stable-%{version} -a0 -a1 -p1

%build
cd %{name}
autoreconf -vif
%configure --enable-photon-gosc \
           --without-x \
           --without-kernel-modules \
           --without-icu \
           --disable-static \
           --with-tirpc \
           --enable-servicediscovery \
           --with-udev-rules-dir=%{_udevrulesdir}

%make_build

%install
install -vdm 755 %{buildroot}%{_unitdir}
install -vdm 755 %{buildroot}%{_datadir}/%{name}
cp -r %{gosc_scripts} %{buildroot}%{_datadir}/%{name}
install -p -m 644 %{SOURCE2} %{buildroot}%{_unitdir}
install -p -m 644 %{SOURCE3} %{buildroot}%{_unitdir}

cd %{name}
%make_install %{?_smp_mflags}
chmod -x %{buildroot}%{_sysconfdir}/pam.d/vmtoolsd

%post
/sbin/ldconfig
%systemd_post vgauthd.service vmtoolsd.service

%preun
%systemd_preun vmtoolsd.service vgauthd.service
# Tell VMware that open-vm-tools is being uninstalled
if [ "$1" = "0" -a                      \
     -e %{_bindir}/vmware-checkvm -a    \
     -e %{_bindir}/vmware-rpctool ] &&  \
     %{_bindir}/vmware-checkvm &> /dev/null; then
  %{_bindir}/vmware-rpctool 'tools.set.version 0' &> /dev/null || /bin/true
fi

%postun
/sbin/ldconfig
%systemd_postun_with_restart vmtoolsd.service vgauthd.service

%clean
rm -rf %{buildroot}/*

%files
%defattr(-,root,root)
%dir %{_libdir}/%{name}
%dir %{_libdir}/%{name}/plugins
%dir %{_libdir}/%{name}/plugins/common
%dir %{_libdir}/%{name}/plugins/vmsvc
%exclude %{_libdir}/%{name}/plugins/vmsvc/libguestInfo.so
%exclude %{_libdir}/%{name}/plugins/vmsvc/libtimeSync.so
%{_libdir}/%{name}/plugins/vmsvc/libdeployPkgPlugin.so
%{_libdir}/%{name}/plugins/vmsvc/libpowerOps.so
%{_libdir}/%{name}/plugins/vmsvc/libresolutionKMS.so
%{_libdir}/%{name}/plugins/vmsvc/libvmbackup.so
%{_libdir}/%{name}/plugins/vmsvc/libcomponentMgr.so
%{_libdir}/%{name}/plugins/common/libhgfsServer.so
%{_libdir}/%{name}/plugins/common/libvix.so
%{_libdir}/%{name}/plugins/vmsvc/libappInfo.so
%{_libdir}/%{name}/plugins/vmsvc/libgdp.so
%{_libdir}/%{name}/plugins/vmsvc/libguestStore.so
%{_libdir}/*.so.*
%exclude %{_libdir}/libvmtools.so.*
%{_bindir}/*
%exclude %{_bindir}/vmtoolsd
%{_sysconfdir}/*
%{_datadir}/%{name}/messages
%{_unitdir}/*
%{_udevrulesdir}/*

%files devel
%defattr(-,root,root)
%{_libdir}/pkgconfig/*.pc
%{_includedir}/*
%{_libdir}/*.so

%files sdmp
%defattr(-,root,root)
%{_libdir}/%{name}/plugins/vmsvc/libserviceDiscovery.so
%{_libdir}/%{name}/serviceDiscovery/scripts/get-versions.sh
%{_libdir}/%{name}/serviceDiscovery/scripts/get-connection-info.sh
%{_libdir}/%{name}/serviceDiscovery/scripts/get-listening-process-info.sh
%{_libdir}/%{name}/serviceDiscovery/scripts/get-listening-process-perf-metrics.sh

%files gosc
%defattr(-,root,root)
%{_datadir}/%{name}/%{gosc_scripts}

%files vmsvc-libguestInfo
%defattr(-,root,root)
%{_libdir}/%{name}/plugins/vmsvc/libguestInfo.so

%files vmsvc-libtimeSync
%defattr(-,root,root)
%{_libdir}/%{name}/plugins/vmsvc/libtimeSync.so

%files libvmtools
%defattr(-,root,root)
%{_libdir}/libvmtools.so.*

%files vmtoolsd-bin
%defattr(-,root,root)
%{_bindir}/vmtoolsd

%changelog
* Mon Dec 14 2026 Shivani Agarwal <shivani.agarwal@broadcom.com> 13.1.10-1
- Upgrade to v13.1.10
* Thu Nov 19 2026 Vamsi Krishna Brahmajosyula <vamsi-krishna.brahmajosyula@broadcom.com> 13.1.0-5
- Revert: net-tools removal
* Wed Nov 04 2026 Brennan Lamoreaux <brennan.lamoreaux@broadcom.com> 13.1.0-4
- Drop optional requirement on net-tools
* Wed Nov 04 2026 Vamsi Krishna Brahmajosyula <vamsi-krishna.brahmajosyula@broadcom.com> 13.1.0-3
- extend release to 91
* Wed Sep 02 2026 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 13.1.0-2
- Remove rpcsvc-proto dependency
* Mon Aug 24 2026 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 13.1.0-1
- Upgrade to v13.1.0
* Sat Aug 15 2026 Vamsi Krishna Brahmajosyula <vamsi-krishna.brahmajosyula@broadcom.com> 13.0.0-10
- Extend to build for 91 and above
* Mon Aug 10 2026 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 13.0.0-9
- Split package further
* Thu Jun 18 2026 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 13.0.0-8
- Require net-tools or hostname
* Wed Jun 03 2026 Harinadh Dommaraju <Harinadh.Dommaraju@broadcom.com> 13.0.0-7
- Release version bump as part of libxml2/libxslt
* Thu May 21 2026 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 13.0.0-6
- Build with fuse3
* Fri May 15 2026 Vamsi Krishna Brahmajosyula <vamsi-krishna.brahmajosyula@broadcom.com> 13.0.0-5
- version bump after glibc is upgraded in 91
* Sun Apr 19 2026 Vamsi Krishna Brahmajosyula <vamsi-krishna.brahmajosyula@broadcom.com> 13.0.0-4
- Fix build with newer glibc
* Mon Mar 23 2026 Mukul Sikka <mukul.sikka@broadcom.com> 13.0.0-3
- Rebuild for libmspack update
* Thu Sep 25 2025 Shivani Agarwal <shivani.agarwal@broadcom.com> 13.0.0-2
- Fix CVE-2025-41244
* Mon Jun 23 2025 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 13.0.0-1
- Upgrade to v13.0.0
* Fri May 09 2025 Ajay Kaher <ajay.kaher@broadcom.com> 12.5.0-2
- Fix for CVE-2025-22247
* Mon Jan 13 2025 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 12.5.0-1
- Upgrade to v12.5.0
* Wed Dec 11 2024 Shivani Agarwal <shivani.agarwal@broadcom.com> 12.4.5-2
- Release bump for SRP compliance
* Mon Jul 15 2024 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 12.4.5-1
- Upgrade to v12.4.5
* Wed May 15 2024 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 12.3.5-2
- Invoke cloud-init with proper args
* Mon Oct 30 2023 Shreenidhi Shedi <sshedi@vmware.com> 12.3.5-1
- Upgrade to v12.3.5
* Fri Oct 20 2023 Shivani Agarwal <shivania2@vmware.com> 12.3.0-2
- Fix CVE-2023-34058, CVE-2023-34059
* Thu Sep 07 2023 Shreenidhi Shedi <sshedi@vmware.com> 12.3.0-1
- Upgrade to v12.3.0
* Tue Aug 29 2023 Shivani Agarwal <shivania2@vmware.com> 12.2.5-2
- Fix CVE-2023-20900
* Tue Jun 20 2023 Shivani Agarwal <shivania2@vmware.com> 12.2.5-1
- Upgrade to version 12.2.5
* Thu Jun 8 2023 Shivani Agarwal <shivania2@vmware.com> 12.2.0-3
- Fix CVE-2023-20867
* Thu May 25 2023 Ashwin Dayanand Kamat <kashwindayan@vmware.com> 12.2.0-2
- Bump version as a part of libxml2 upgrade
* Fri Mar 10 2023 Shivani Agarwal <shivania2@vmware.com> 12.2.0-1
- Upgrade to version 12.2.0
* Tue Dec 06 2022 Ashwin Dayanand Kamat <kashwindayan@vmware.com> 12.1.5-2
- Bump version as a part of xmlsec1 upgrade
* Wed Nov 30 2022 Shreenidhi Shedi <sshedi@vmware.com> 12.1.5-1
- Upgrade to v12.1.5
* Sun Nov 13 2022 Shreenidhi Shedi <sshedi@vmware.com> 12.1.0-3
- Bump version as a part of libtirpc upgrade
* Fri Oct 21 2022 Ashwin Dayanand Kamat <kashwindayan@vmware.com> 12.1.0-2
- Bump version as a part of xmlsec1 upgrade
* Sat Aug 27 2022 Shreenidhi Shedi <sshedi@vmware.com> 12.1.0-1
- Upgrade to v12.1.0
* Wed Aug 17 2022 Shivani Agarwal <shivania2@vmware.com> 12.0.5-2
- Fix CVE-2022-31676
* Thu May 26 2022 Shivani Agarwal <shivania2@vmware.com> 12.0.5-1
- Upgrade to version 12.0.5.
* Mon May 9 2022 Shivani Agarwal <shivania2@vmware.com> 12.0.0-1
- Upgrade to version 12.0.0
* Mon Apr 25 2022 Shivani Agarwal <shivania2@vmware.com> 11.3.5-7
- Update root password change command in gosc-scripts
* Fri Nov 26 2021 Shreenidhi Shedi <sshedi@vmware.com> 11.3.5-6
- Workaround for "Unknown ioctl 1976" issue on aarch64
* Mon Nov 08 2021 Satya Naga Vasamsetty <svasamsetty@vmware.com> 11.3.5-5
- Bump up release for openssl
* Tue Oct 26 2021 Shreenidhi Shedi <sshedi@vmware.com> 11.3.5-4
- Make GOSC scripts depend on full version of open-vm-tools
* Mon Oct 25 2021 Shreenidhi Shedi <sshedi@vmware.com> 11.3.5-3
- Make GOSC scripts depend only on major version of open-vm-tools
* Thu Oct 14 2021 Shreenidhi Shedi <sshedi@vmware.com> 11.3.5-2
- Move GOSC scripts to sub package
* Tue Sep 28 2021 Shreenidhi Shedi <sshedi@vmware.com> 11.3.5-1
- Upgrade to version 11.3.5
* Tue Jun 22 2021 Shreenidhi Shedi <sshedi@vmware.com> 11.3.0-1
- Upgrade to version 11.3.0
* Thu Apr 08 2021 Oliver Kurth <okurth@vmware.com> 11.2.5-2
- no need for libdnet
* Sat Jan 16 2021 Shreenidhi Shedi <sshedi@vmware.com> 11.2.5-1
- Upgrade to version 11.2.5 & enabled sdmp plugin support
* Mon Nov 09 2020 Shreenidhi Shedi <sshedi@vmware.com> 11.2.0-1
- Upgrade to version 11.2.0
* Thu Nov 05 2020 Shreenidhi Shedi <sshedi@vmware.com> 11.1.5-5
- GOSC - add users section of cloud config yaml only if password field is present
* Mon Oct 12 2020 Shreenidhi Shedi <sshedi@vmware.com> 11.1.5-4
- Fixed systemd in `Requires` section
- Updated gosc to 1.3.1 & following are new changes in gosc
- Explicitly make fqdn empty to change hostname
- Fixed DHCP setting logic while creating network file
- Enclose permission within single quotes
- Use `passwd` command to set root password in gosc-scripts as `openssl passwd` crashes in fips mode.
* Tue Sep 29 2020 Satya Naga Vasamsetty <svasamsetty@vmware.com> 11.1.5-3
- openssl 1.1.1
* Tue Sep 08 2020 Shreenidhi Shedi <sshedi@vmware.com> 11.1.5-2
- Updated gosc-scripts version to 1.3
- Do 'cloud-init clean -ls' before calling init
- gosc scripts location changed to /usr/share/open-vm-tools/gosc-scripts/
- Use 'hashed_passwd' & 'lock_passwd' instead of 'passwd' & 'lock-passwd'
* Fri Aug 28 2020 Gerrit Photon <photon-checkins@vmware.com> 11.1.5-1
- Automatic Version Bump
* Wed Aug 12 2020 Oliver Kurth <okurth@vmware.com>
- remove xerces and xml-security dependencies
* Thu Jul 09 2020 Shreenidhi Shedi <sshedi@vmware.com> 11.1.0-1
- Upgrade to version 11.1.0
- Added gosc DEFAULT-RUN-POST-CUST-SCRIPT changes
* Thu Mar 12 2020 Shreenidhi Shedi <sshedi@vmware.com> 11.0.5-1
- Upgrade version to 11.0.5
* Mon Mar 09 2020 Shreenidhi Shedi <sshedi@vmware.com> 10.3.10-9
- Fix gosc script vmtoolsd path - revisited
* Thu Feb 20 2020 Keerthana K <keerthanak@vmware.com> 10.3.10-8
- Fix gosc script vmtoolsd path.
* Wed Dec 18 2019 Shreyas B. <shreyasb@vmware.com> 10.3.10-7
- Start vmtoolsd after dbus service.
* Thu Oct 31 2019 Keerthana K <keerthanak@vmware.com> 10.3.10-6
- Check enable-custom-script only when there is custom script added in spec.
* Mon Oct 21 2019 Keerthana K <keerthanak@vmware.com> 10.3.10-5
- Remove the /etc/security directory from the guest vm-support bundle.
* Wed Oct 16 2019 Keerthana K <keerthanak@vmware.com> 10.3.10-4
- Change to Stop customization unless the custom script is explictly enabled by tools config.
* Fri Oct 11 2019 Anish Swaminathan <anishs@vmware.com> 10.3.10-3
- Update memory leak fix patch to include
- https://github.com/vmware/open-vm-tools/commit/26b9edbeb79d1c67b9ae73a0c97c48999c1fb503
* Thu Sep 19 2019 Keerthana K <keerthanak@vmware.com> 10.3.10-2
- Fix memory leak issues in vix.
- Added enable-custom-scripts parsing code in GOSC scripts.
* Wed May 08 2019 Ankit Jain <ankitja@vmware.com> 10.3.10-1
- Updating version to 10.3.10
* Wed Mar 27 2019 Anish Swaminathan <anishs@vmware.com> 10.3.0-4
- Start vmtoolsd before cloud-init
* Tue Jan 29 2019 Tapas Kundu <tkundu@vmware.com> 10.3.0-3
- Fix to remove all files associated with open-vm-tools on uninstallation.
* Mon Oct 22 2018 Ajay Kaher <akaher@vmware.com> 10.3.0-2
- Adding BuildArch
* Tue Sep 25 2018 Alexey Makhalov <amakhalov@vmware.com> 10.3.0-1
- Version update. Use rpcsvc-proto, libtirpc, xmlsec1
* Tue Jul 10 2018 Keerthana K <keerthanak@vmware.com> 10.2.0-4
- Fix for post custom script failure.
* Mon Apr 09 2018 Srivatsa S. Bhat <srivatsa@csail.mit.edu> 10.2.0-3
- Revert regex changes to gosc scripts.
* Wed Mar 21 2018 Anish Swaminathan <anishs@vmware.com> 10.2.0-2
- Fix gosc patch to call customization
* Wed Jan 24 2018 Kumar Kaushik <kaushikk@vmware.com> 10.2.0-1
- Updating version to 10.2.0.
* Tue Aug 22 2017 Kumar Kaushik <kaushikk@vmware.com> 10.1.10-1
- Updating version to 10.1.10, removing upstream patches.
* Fri Jun 23 2017 Xiaolin Li <xiaolinl@vmware.com> 10.1.5-6
- Add libdnet-devel and libmspack-devel to BuildRequires, add devel package.
* Mon Jun 05 2017 Bo Gan <ganb@vmware.com> 10.1.5-5
- Fix dependency
* Thu Apr 20 2017 Kumar Kaushik <kaushikk@vmware.com> 10.1.5-4
- Timezone customization, PR # 1684889
* Fri Apr 07 2017 Kumar Kaushik <kaushikk@vmware.com> 10.1.5-3
- Applying tmp race condition patch, PR #1733669
* Fri Mar 24 2017 Alexey Makhalov <amakhalov@vmware.com> 10.1.5-2
- Added *-sysmacros.patch to fix build issue with glibc-2.25
* Fri Mar 03 2017 Kumar Kaushik <kaushikk@vmware.com> 10.1.5-1
- Updating version to 10.1.5
* Wed Dec 07 2016 Xiaolin Li <xiaolinl@vmware.com> 10.1.0-2
- BuildRequires Linux-PAM-devel
* Mon Nov 21 2016 Kumar Kaushik <kaushikk@vmware.com> 10.1.0-1
- Updating version to 10.1.0
* Wed Oct 05 2016 Kumar Kaushik <kaushikk@vmware.com> 10.0.5-14
- Adding proper entry to /etc/hosts for IPv6.
* Tue Oct 04 2016 ChangLee <changLee@vmware.com> 10.0.5-13
- Modified %check
* Thu Jun 23 2016 Kumar Kaushik <kaushikk@vmware.com> 10.0.5-12
- Avoiding recustomization of hostname, bug#1678537.
* Mon Jun 13 2016 Kumar Kaushik <kaushikk@vmware.com> 10.0.5-11
- Adding IPv6 Support for VCHA in customization.
* Tue May 24 2016 Priyesh Padmavilasom <ppadmavilasom@vmware.com> 10.0.5-10
- GA - Bump release of all rpms
* Wed May 04 2016 Anish Swaminathan <anishs@vmware.com> 10.0.5-9
- Edit scriptlets.
* Fri Apr 29 2016 Kumar Kaushik <kaushikk@vmware.com> 10.0.5-8
- Combining all GOSC scripts patches and fixing bug#1648133.
* Tue Apr 19 2016 Kumar Kaushik <kaushikk@vmware.com> 10.0.5-7
- Fixing libDeploy not to overwrite for SRM cust needs.
* Tue Mar 29 2016 Kumar Kaushik <kaushikk@vmware.com> 10.0.5-6
- Replacing timedatectl with systemd patch..
* Fri Mar 25 2016 Kumar Kaushik <kaushikk@vmware.com> 10.0.5-5
- Time data ctl fix for ignoring message print in stderr.
* Tue Feb 09 2016 Mahmoud Bassiouny <mbassiouny@vmware.com> 10.0.5-4
- Preserve network onboot config.
* Wed Feb 03 2016 Anish Swaminathan <anishs@vmware.com> 10.0.5-3
- Add vgauthd service.
* Tue Feb 02 2016 Kumar Kaushik <kaushikk@vmware.com> 10.0.5-2
- Making interface file name according to convention.
* Tue Jan 26 2016 Anish Swaminathan <anishs@vmware.com> 10.0.5-1
- Upgrade version.
* Wed Dec 09 2015 Anish Swaminathan <anishs@vmware.com> 10.0.0-13
- Edit post script.
* Fri Nov 27 2015 Sharath George <sharathg@vmware.com> 10.0.0-12
- Correcting path of pam file.
* Tue Sep 15 2015 Kumar Kaushik <kaushikk@vmware.com> 10.0.0-11
- Adding ssh RSA public support for password-less login.
* Wed Sep 09 2015 Kumar Kaushik <kaushikk@vmware.com> 10.0.0-10
- Adding option to modify /etc/hosts for lightwave on optional basis.
* Wed Sep 09 2015 Kumar Kaushik <kaushikk@vmware.com> 10.0.0-9
- Fixing once in while issue related to customization failure.
* Wed Sep 02 2015 Kumar Kaushik <kaushikk@vmware.com> 10.0.0-8
- Fixing systemd cloud-init and GOSC cloud-init race.
* Tue Sep 01 2015 Kumar Kaushik <kaushikk@vmware.com> 10.0.0-7
- Fixing GOSC counter bug.
* Wed Aug 26 2015 Kumar Kaushik <kaushikk@vmware.com> 10.0.0-6
- Avoiding reboot after successful customization.
* Tue Aug 25 2015 Kumar Kaushik <kaushikk@vmware.com> 10.0.0-5
- Adding support for NFS mount in GOSC scripts.
* Thu Aug 20 2015 Kumar Kaushik <kaushikk@vmware.com> 10.0.0-4
- Fixing GOSC-libdeploy return code problem.
* Thu Aug 13 2015 Kumar Kaushik <kaushikk@vmware.com> 10.0.0-3
- Combining all GOSC patches and adding support for lightwave.
* Wed Aug 12 2015 Alexey Makhalov <amakhalov@vmware.com> 10.0.0-2
- Build with fuse support.
* Wed Aug 12 2015 Alexey Makhalov <amakhalov@vmware.com> 10.0.0-1
- Update version to 10.0.0.
* Tue Aug 11 2015 Kumar Kaushik <kaushikk@vmware.com> 9.10.0-7
- VCA initial login password issue fix.
* Wed Aug 05 2015 Kumar Kaushik <kaushikk@vmware.com> 9.10.0-6
- Adding preun and post install commands.
* Thu Jul 30 2015 Kumar Kaushik <kaushikk@vmware.com> 9.10.0-5
- Adding Blob configuation support to GOSC scripts.
* Thu Jul 09 2015 Kumar Kaushik <kaushikk@vmware.com> 9.10.0-4
- Fixing GOSC to work on VCA.
* Tue Apr 21 2015 Kumar Kaushik <kaushikk@vmware.com> 9.10.0-3
- Adding guest optimizations support for photon.
* Tue Apr 21 2015 Divya Thaluru <dthaluru@vmware.com> 9.10.0-2
- Added open-vm-tools-stderr_r-fix upstream patch and removed glibc patch.
* Thu Nov 06 2014 Sharath George <sharathg@vmware.com> 9.10.0-1
- Initial version
