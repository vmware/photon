%global build_if %{photon_subrelease} <= 91

Summary:        Logrotate
Name:           logrotate
Version:        3.22.0
Release:        3.1%{?dist}
URL:            https://github.com/logrotate/logrotate/
Source0:        https://github.com/logrotate/logrotate/archive/%{name}-%{version}.tar.gz

Source1: license.txt
%include %{SOURCE1}
Group:          System Environment/Base
Vendor:         VMware, Inc.
Distribution:   Photon
BuildRequires:  popt-devel
BuildRequires:  systemd
Requires:       systemd
Requires:       popt

%description
The logrotate utility is designed to simplify the administration of log files
on a system which generates a lot of log files. Logrotate allows for the
automatic rotation compression, removal and mailing of log files. Logrotate can
be set to handle a log file daily, weekly, monthly or when the log file gets to
a certain size.

%prep
%autosetup

%build
./autogen.sh
%configure
# logrotate code has misleading identation and GCC 6.3 does not like it.
make %{?_smp_mflags} CFLAGS="-Wno-error=misleading-indentation -g -O2"

%install
make DESTDIR=%{buildroot} %{?_smp_mflags} install
mkdir -p %{buildroot}%{_unitdir}
install -vd %{buildroot}%{_sysconfdir}/logrotate.d
install -p -m 644 examples/logrotate.conf %{buildroot}%{_sysconfdir}/logrotate.conf
install -p -m 644 examples/logrotate.{service,timer} %{buildroot}%{_unitdir}/
install -vd %{buildroot}%{_sysconfdir}/cron.daily
install -p -m 755 examples/logrotate.cron %{buildroot}%{_sysconfdir}/cron.daily/logrotate
install -vd %{buildroot}%{_localstatedir}/lib/logrotate
install -p -m 644 examples/btmp %{buildroot}%{_sysconfdir}/logrotate.d/btmp
install -p -m 644 examples/wtmp %{buildroot}%{_sysconfdir}/logrotate.d/wtmp
touch %{buildroot}%{_localstatedir}/lib/logrotate/logrotate.status

%post
%systemd_post logrotate.{service,timer}

%preun
%systemd_preun logrotate.{service,timer}

%postun -p /bin/sh
%systemd_postun_with_restart logrotate.{service,timer}

%files
%defattr(-,root,root)
%dir %{_sysconfdir}/cron.daily
%config(noreplace) %{_sysconfdir}/cron.daily/logrotate
%config(noreplace) %{_sysconfdir}/logrotate.conf
%config(noreplace) %{_sysconfdir}/logrotate.d/btmp
%config(noreplace) %{_sysconfdir}/logrotate.d/wtmp
%{_unitdir}/logrotate.service
%{_unitdir}/logrotate.timer
%dir %{_sysconfdir}/logrotate.d
%{_sbindir}/logrotate
%{_mandir}/man5/logrotate.conf.5.gz
%{_mandir}/man8/logrotate.8.gz
%dir %{_localstatedir}/lib/logrotate
%{_localstatedir}/lib/logrotate/logrotate.status

%changelog
* Tue Dec 15 2026 Alexey Makhalov <alexey.makhalov@broadcom.com> 3.22.0-3.1
- Bump after moving to SPECS/91
* Fri Feb 06 2026 Harinadh Dommaraju <Harinadh.Dommaraju@broadcom.com> 3.22.0-3
- install wtmp/btmp definitions to logrotate.d
* Thu Dec 12 2024 Ajay Kaher <ajay.kaher@broadcom.com> 3.22.0-2
- Release bump for SRP compliance
* Fri Nov 08 2024 Tapas Kundu <tapas.kundu@broadcom.com> 3.22.0-1
- Update to 3.22.0
* Thu May 26 2022 Gerrit Photon <photon-checkins@vmware.com> 3.20.1-1
- Automatic Version Bump
* Mon Apr 18 2022 Gerrit Photon <photon-checkins@vmware.com> 3.19.0-1
- Automatic Version Bump
* Wed Mar 24 2021 Prashant S Chauhan <psinghchauha@vmware.com> 3.18.0-1
- Update to version 3.18.0
* Tue Jul 14 2020 Gerrit Photon <photon-checkins@vmware.com> 3.17.0-1
- Automatic Version Bump
* Mon Jun 22 2020 Gerrit Photon <photon-checkins@vmware.com> 3.16.0-1
- Automatic Version Bump
* Wed Sep 05 2018 Srivatsa S. Bhat <srivatsa@csail.mit.edu> 3.14.0-1
- Update to version 3.14.0
* Mon Jul 31 2017 Kumar Kaushik <kaushikk@vmware.com> 3.11.0-3
- Creating /etc/logrotate.d folder as part of package installation, Bug#1878180.
* Wed Jun 14 2017 Anish Swaminathan <anishs@vmware.com> 3.11.0-2
- Mark config files as noreplace
* Fri Apr 14 2017 Kumar Kaushik <kaushikk@vmware.com> 3.11.0-1
- Updating version to 3.11.0
* Mon Mar 13 2017 Alexey Makhalov <amakhalov@vmware.com> 3.9.1-3
- Compilation for gcc 6.3
* Tue May 24 2016 Priyesh Padmavilasom <ppadmavilasom@vmware.com> 3.9.1-2
- GA - Bump release of all rpms
* Wed Jun 24 2015 Divya Thaluru <dthaluru@vmware.com> 3.9.1-1
- Initial build. First version.
