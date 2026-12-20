%global build_if %{photon_subrelease} >= 92

Summary:        A JavaScript runtime built on Chrome's V8 JavaScript engine.
Name:           nodejs
Version:        26.15.1
Release:        1%{?dist}
Group:          Applications/System
Vendor:         VMware, Inc.
Distribution:   Photon
URL:            https://github.com/nodejs/node

Source0: https://nodejs.org/download/release/v%{version}/node-v%{version}.tar.gz

Source1: license.txt
%include %{SOURCE1}

BuildRequires:  (coreutils or coreutils-selinux)
BuildRequires:  clang-devel
BuildRequires:  zlib-devel
BuildRequires:  zstd-devel
BuildRequires:  python3-devel
BuildRequires:  which
BuildRequires:  openssl-devel
BuildRequires:  nghttp2-devel
BuildRequires:  ninja-build
BuildRequires:  python3-jinja2
BuildRequires:  python3-markupsafe

Requires:       python3
Requires:       (coreutils or coreutils-selinux)
Requires:       nghttp2
Requires:       openssl
Requires:       libstdc++
Requires:       libgcc
Requires:       zlib
Requires:       zstd

%description
Node.js is a JavaScript runtime built on Chrome's V8 JavaScript engine. Node.js uses an event-driven, non-blocking I/O model that makes it lightweight and efficient. The Node.js package ecosystem, npm, is the largest ecosystem of open source libraries in the world.

%package        devel
Summary:        Development files node
Group:          System Environment/Base
Requires:       %{name} = %{version}-%{release}

%description    devel
The nodejs-devel package contains libraries, header files and documentation
for developing applications that use nodejs.

%prep
%autosetup -p1 -n node-v%{version}

rm -r deps/zlib \
      deps/zstd \
      deps/nghttp2

rm -r deps/v8/third_party/glibc \
       deps/v8/third_party/jsoncpp \
       deps/v8/third_party/re2 \
       deps/v8/third_party/jinja2 \
       deps/v8/third_party/markupsafe

%build
# Node.js 26 requires GCC >= 13.2 or Clang >= 19.1
export CC=clang
export CXX=clang++

%{python3} configure.py \
  --ninja \
  --prefix=%{_prefix} \
  --libdir=%{_libdir} \
  --shared-nghttp2 \
  --shared-openssl \
  --shared-zlib \
  --shared-zstd \
  --with-intl=small-icu \
  --openssl-use-def-ca-store

# Do not use all cores to prevent resource exhaustion
build_jobs="$(( ($(nproc)+1) / 2 ))"
ninja -v -j${build_jobs} -C out/Release

%install
%make_install %{?_smp_mflags}

# Remove unneeded files from node_modules
for FILE in .gitmodules .gitignore .npmignore .travis.yml \*.py[co]; do
  find %{buildroot}%{_libdir}/node_modules/ -name "$FILE" -delete
done

%if 0%{?with_check}
%check
%make_build cctest
%endif

%post -p /sbin/ldconfig
%postun -p /sbin/ldconfig

%files
%defattr(-,root,root)
%{_bindir}/*
%{_libdir}/node_modules/*
%{_mandir}/man*/*

%files devel
%defattr(-,root,root)
%{_includedir}/*
%{_docdir}/node/lldb_commands.py
%{_docdir}/node/gdbinit

%changelog
* Sun Dec 20 2026 Vamsi Krishna Brahmajosyula <vamsi-krishna.brahmajosyula@broadcom.com> 26.15.1-1
- Upgrade to 26.15.1, fixes CVE-2026-143945
* Wed Dec 09 2026 Vamsi Krishna Brahmajosyula <vamsi-krishna.brahmajosyula@broadcom.com> 26.15.0-1
- Upgrade to 26.15.0 to fix CVE-2026-143941, CVE-2026-143942, CVE-2026-143943, CVE-2026-143948,
- CVE-2026-143884, CVE-2026-144275, CVE-2026-143937, CVE-2026-143938, CVE-2026-143940,
- CVE-2026-144276, CVE-2026-144277, CVE-2026-143947, CVE-2026-144283, CVE-2026-123873,
- CVE-2026-143936, CVE-2026-143949, CVE-2026-143946
* Wed Nov 18 2026 Shivani Agarwal <shivani.agarwal@broadcom.com> 26.13.1-1
- Upgrade to v26.13.1 to fix multiple CVEs
- Drop respect-openssl-api-level.patch, merged upstream
* Mon Nov 16 2026 Guruswamy Basavaiah <guruswamy.basavaiah@broadcom.com> 26.12.1-1
- Upgrade to v26.12.1
- Build with clang as nodejs 26 requires GCC >= 13.2 or Clang >= 19.1
- Disable LTO as Photon clang has no LTO-capable linker (lld or LLVMgold)
- corepack is no longer bundled with nodejs from v25
* Wed Nov 11 2026 Shivani Agarwal <shivani.agarwal@broadcom.com> 24.22.1-3
- Fix CVE-2026-102276, CVE-2026-102278
* Wed Nov 04 2026 Vamsi Krishna Brahmajosyula <vamsi-krishna.brahmajosyula@broadcom.com> 24.22.1-2
- extend release to 91
* Sat Oct 24 2026 Guruswamy Basavaiah <guruswamy.basavaiah@broadcom.com> 24.22.1-1
- Upgrade to v24.22.1
* Thu Oct 22 2026 Vamsi Krishna Brahmajosyula <vamsi-krishna.brahmajosyula@broadcom.com> 24.19.0-5
- Fix CVE-2026-111497, CVE-2026-105482, CVE-2026-105483, CVE-2026-106069
* Thu Oct 22 2026 Vamsi Krishna Brahmajosyula <vamsi-krishna.brahmajosyula@broadcom.com> 24.19.0-4
- Reject TLS chains containing compromised eMudhra intermediate CA keys
* Thu Oct 15 2026 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 24.19.0-3
- Update timezone to 2026e
* Sat Aug 15 2026 Vamsi Krishna Brahmajosyula <vamsi-krishna.brahmajosyula@broadcom.com> 24.19.0-2
- Extend to build for 91 and above
* Tue Aug 04 2026 Shivani Agarwal <shivani.agarwal@broadcom.com> 24.19.0-1
- Upgrade to 24.19.0 and fix CVE-2026-58042, CVE-2026-58041, CVE-2026-58043
- CVE-2026-58046, CVE-2026-58048
* Thu Jun 25 2026 Shivani Agarwal <shivani.agarwal@broadcom.com> 24.18.0-1
- Upgrade to 24.18.0
* Tue Jun 23 2026 Shivani Agarwal <shivani.agarwal@broadcom.com> 24.17.0-1
- Fix CVE-2026-48937
* Fri Jun 05 2026 Shivani Agarwal <shivani.agarwal@broadcom.com> 24.16.0-1
- Upgrade to 24.16.0
* Fri May 15 2026 Vamsi Krishna Brahmajosyula <vamsi-krishna.brahmajosyula@broadcom.com> 24.14.1-3
- Extended to build for subrelease 91 and above
* Wed Apr 22 2026 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 24.14.1-2
- Build with -fno-ipa-icf
- https://github.com/nodejs/node/issues/47865
* Fri Apr 03 2026 Shivani Agarwal <shivani.agarwal@broadcom.com> 24.14.1-1
- Upgrade to 24.14.1
* Wed Mar 18 2026 Prashant S Chauhan <prashant.singh-chauhan@broadcom.com> 24.14.0-2
- Bump version as a part of python3.14 upgrade
* Thu Mar 05 2026 Shivani Agarwal <shivani.agarwal@broadcom.com> 24.14.0-1
- Upgrade to 24.14.0
* Mon Feb 02 2026 Shivani Agarwal <shivani.agarwal@broadcom.com> 22.22.0-1
- Upgrade to 22.22.0 to fix multiple CVE's
* Thu Jan 08 2026 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 22.17.1-3
- Use ninja for building
- Use system provided packages for building
* Tue Aug 05 2025 Srinidhi Rao <srinidhi.rao@broadcom.com> 22.17.1-2
- Cleanup licenses
* Tue Jul 22 2025 Shivani Agarwal <shivani.agarwal@broadcom.com> 22.17.1-1
- Upgrade to 22.17.1 to fix CVE-2025-27210
* Mon Jun 23 2025 Shivani Agarwal <shivani.agarwal@broadcom.com> 22.16.0-1
- Upgrade to 22.16.0
* Wed Dec 11 2024 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 22.12.0-2
- Release bump for SRP compliance
* Wed Dec 04 2024 Shivani Agarwal <shivani.agarwal@broadcom.com> 22.12.0-1
- Upgrade to 22.12.0
* Wed Aug 21 2024 Mukul Sikka <mukul.sikka@broadcom.com> 20.16.0-1
- Upgrade to 20.16.0
* Mon Jul 15 2024 Shivani Agarwal <shivani.agarwal@broadcom.com> 20.15.1-1
- Upgrade to 20.15.1 to fix CVE-2024-22020, CVE-2024-36138, CVE-2024-22018, CVE-2024-37372, CVE-2024-36137
* Wed Apr 10 2024 Shivani Agarwal <shivani.agarwal@broadcom.com> 20.12.1-1
- Upgrade to 20.12.1 to fix CVE-2024-27982, CVE-2024-27983
* Mon Feb 19 2024 Shivani Agarwal <shivani.agarwal@broadcom.com> 20.11.1-1
- Upgrade to 20.11.1 to fix CVE-2024-21892, CVE-2024-22017, CVE-2024-22019,
- CVE-2023-46809, CVE-2024-22025, CVE-2024-21891, CVE-2024-21896, CVE-2024-21890
* Wed Dec 06 2023 Prashant S Chauhan <psinghchauha@vmware.com> 20.10.0-1
- Upgrade to 20.10.0
- Remove node.stp as systemtap support has been removed
* Mon Oct 30 2023 Shivani Agarwal <shivania2@vmware.com> 18.18.2-1
- Upgrade to 18.18.2 to fix CVE-2023-38552
* Thu Aug 24 2023 Shivani Agarwal <shivania2@vmware.com> 18.17.1-1
- Upgrade to 18.17.1 to CVE-2023-32006
* Tue Jun 27 2023 Siju Maliakkal <smaliakkal@vmware.com> 18.16.1-1
- Upgrade to 18.16.1 to fix CVE-2023-30581, CVE-2023-30585
- CVE-2023-30588, CVE-2023-30589, CVE-2023-30590
* Wed May 17 2023 Shivani Agarwal <shivania2@vmware.com> 18.16.0-1
- Upgrade version to Fix CVE-2022-43548, CVE-2023-23918, CVE-2023-23920
- CVE-2023-23919, CVE-2022-3602, CVE-2022-3786
* Fri Apr 14 2023 Shreenidhi Shedi <sshedi@vmware.com> 18.10.0-4
- Bump version as a part of zlib upgrade
* Sun Feb 12 2023 Shreenidhi Shedi <sshedi@vmware.com> 18.10.0-3
- Fix requires
* Tue Dec 06 2022 Prashant S Chauhan <psinghchauha@vmware.com> 18.10.0-2
- Update release to compile with python 3.11
* Mon Oct 10 2022 Prashant S Chauhan <psinghchauha@vmware.com> 18.10.0-1
- Update to 18.10.0 to compile with python 3.11
* Thu Mar 18 2021 Piyush Gupta <gpiyush@vmware.com> 14.16.0-1
- Upgrade to 14.16.0
* Tue Oct 13 2020 Tapas Kundu <tkundu@vmware.com> 14.13.1-1
- Update to 14.13.1 to build with python3.9
* Mon Jul 06 2020 Tapas Kundu <tkundu@vmware.com> 14.5.0-1
- Update nodejs
* Tue Jun 23 2020 Tapas Kundu <tkundu@vmware.com> 10.15.2-2
- Build with python2
* Thu Apr 25 2019 Ankit Jain <ankitja@vmware.com> 10.15.2-1
- Updated to 10.15.2
* Thu Jan 10 2019 Alexey Makhalov <amakhalov@vmware.com> 10.14.1-2
- Added BuildRequires python2, which
* Tue Jan 08 2019 Siju Maliakkal <smaliakkal@vmware.com> 10.14.1-1
- Upgrade to 10.14.1 LTS
* Thu Sep 20 2018 Him Kalyan Bordoloi <bordoloih@vmware.com> 9.11.2-1
- Updated to version 9.11.2
* Mon Sep 10 2018 Him Kalyan Bordoloi <bordoloih@vmware.com> 9.9.0-1
- Updated to version 9.9.0
* Wed Feb 14 2018 Xiaolin Li <xiaolinl@vmware.com> 8.3.0-1
- Updated to version 8.3.0
* Fri Oct 13 2017 Alexey Makhalov <amakhalov@vmware.com> 7.7.4-4
- Remove BuildArch
* Mon Sep 18 2017 Alexey Makhalov <amakhalov@vmware.com> 7.7.4-3
- Requires coreutils or toybox
* Fri Jul 14 2017 Chang Lee <changlee@vmware.com> 7.7.4-2
- Updated %check
* Mon Mar 20 2017 Xiaolin Li <xiaolinl@vmware.com> 7.7.4-1
- Initial packaging for Photon
