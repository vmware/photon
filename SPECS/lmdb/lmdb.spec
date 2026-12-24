%global build_if %{photon_subrelease} >= 91

Summary:       Lightning memory-mapped database
Name:          lmdb
Version:       0.9.36
Release:       1%{?dist}
Group:         System/Libraries
Vendor:        VMware, Inc.
URL:           https://www.openldap.org/software/repo.html
Distribution:  Photon

Source0:       https://github.com/LMDB/lmdb/archive/LMDB_%{version}.tar.gz
Source1:       %{name}.pc.in

Source2: license.txt
%include %{SOURCE2}

Patch0: lmdb-make.patch

Requires: %{name}-libs = %{version}-%{release}

%description
An ultra-fast, ultra-compact, crash-proof key-value embedded data store.

%package       devel
Summary:       Development files for lmdb
Requires:      %{name} = %{version}-%{release}

%description   devel
Development files for lmdb

%package       libs
Summary:       Shared libraries for lmdb
# Build sandbox installs older lmdb-libs
# so this provides is necessary for now, can be removed later
Provides:      liblmdb.so()(64bit)

%description   libs
Shared libraries for lmdb

%package        doc
Summary:        Documentation files for %{name}
BuildArch:      noarch
Conflicts:      %{name} < 0.9.36-1
Conflicts:      %{name}-libs < 0.9.36-1

%description    doc
The %{name}-doc package contains automatically generated documentation for %{name}.

%prep
%autosetup -p1 -n lmdb-LMDB_%{version}

%build
cd libraries/liblmdb
%make_build

%install
cd libraries/liblmdb
%make_install

mkdir -p %{buildroot}%{_docdir}/%{name} \
    %{buildroot}%{_defaultlicensedir}/%{name} \
    %{buildroot}%{_libdir}/pkgconfig

install -m0644 COPYRIGHT %{buildroot}%{_docdir}/%{name}
install -m0644 LICENSE %{buildroot}%{_defaultlicensedir}/%{name}

# resolve /usr/bin/mdb_stat conflict with ligthwave-post by renaming the binary
mv %{buildroot}%{_bindir}/mdb_stat %{buildroot}%{_bindir}/mdb_stat_lmdb

# accordingly rename the man page
mv %{buildroot}%{_mandir}/man1/mdb_stat.1 %{buildroot}%{_mandir}/man1/mdb_stat_lmdb.1

# Install pkgconfig file
sed -e 's:@PREFIX@:%{_prefix}:g' \
    -e 's:@EXEC_PREFIX@:%{_exec_prefix}:g' \
    -e 's:@LIBDIR@:%{_libdir}:g' \
    -e 's:@INCLUDEDIR@:%{_includedir}:g' \
    -e 's:@PACKAGE_VERSION@:%{version}:g' \
    %{SOURCE1} > lmdb.pc

install -Dpm 0644 -t %{buildroot}%{_libdir}/pkgconfig lmdb.pc

%post libs -p /sbin/ldconfig
%postun libs -p /sbin/ldconfig

%clean
rm -rf %{buildroot}/*

%files
%defattr(-,root,root)
%{_bindir}/*

%files devel
%defattr(-,root,root)
%{_includedir}/*
%{_libdir}/pkgconfig/%{name}.pc
%{_libdir}/*.so

%files libs
%defattr(-,root,root)
%{_libdir}/*.so.*
%exclude %{_libdir}/*.a

%files doc
%defattr(-,root,root)
%{_mandir}/*
%{_docdir}/%{name}/COPYRIGHT
%{_defaultlicensedir}/%{name}/LICENSE

%changelog
*  Sun Dec 20 2026 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 0.9.36-1
-  Upgrade to v0.9.36
*  Thu Dec 12 2024 Ajay Kaher <ajay.kaher@broadcom.com> 0.9.29-2
-  Release bump for SRP compliance
*  Mon Apr 18 2022 Gerrit Photon <photon-checkins@vmware.com> 0.9.29-1
-  Automatic Version Bump
*  Tue Apr 13 2021 Gerrit Photon <photon-checkins@vmware.com> 0.9.28-1
-  Automatic Version Bump
*  Fri Jan 22 2021 Dweep Advani <dadvani@vmware.com> 0.9.24-2
-  Resolve /usr/bin/mdb_stat conflict by renaming to mdb_stat_lmdb
*  Thu Jul 16 2020 Gerrit Photon <photon-checkins@vmware.com> 0.9.24-1
-  Automatic Version Bump
*  Tue Jan 22 2019 Priyesh Padmavilasom <ppadmavilasom@vmware.com> 0.9.22-2
-  add libs package for library. tools and man in main package.
*  Wed Sep 05 2018 Srivatsa S. Bhat <srivatsa@csail.mit.edu> 0.9.22-1
-  Update to version 0.9.22
*  Wed Dec 13 2017 Priyesh Padmavilasom <ppadmavilasom@vmware.com> 0.9.21-1
-  Initial
