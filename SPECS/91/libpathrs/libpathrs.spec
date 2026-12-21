%global build_if %{photon_subrelease} == 91

Summary:        C-friendly API to make path resolution safer on Linux
Name:           libpathrs
Version:        0.2.7
Release:        0.1%{?dist}
Group:          System Environment/Libraries
URL:            https://github.com/cyphar/libpathrs
Vendor:         VMware, Inc.
Distribution:   Photon

Source0: https://github.com/cyphar/libpathrs/archive/refs/tags/v%{version}.tar.gz#/%{name}-%{version}.tar.gz

# Steps to generate this tarball:
# Extract libpathrs tarball
# export CARGO_HOME=<empty dir>
# cargo fetch --locked
# cd $CARGO_HOME
# tar czf <tar-name>.tar.gz registry
Source1: %{name}-registry-%{version}-1%{?dist}.tar.gz

Source2: license.txt
%include %{SOURCE2}

BuildRequires:  rust
BuildRequires:  clang
BuildRequires:  lld
BuildRequires:  make

Requires:       glibc
Requires:       libgcc

%description
libpathrs is a library for safe path resolution on Linux. It provides a
C-friendly API (and a Rust API) that makes it possible to resolve paths inside
a root directory without being vulnerable to symlink or rename races, which
are the root cause of many container breakout vulnerabilities. It is primarily
used by runc.

%package devel
Summary:        Development files for libpathrs
Group:          Development/Libraries
Requires:       %{name} = %{version}-%{release}

%description devel
Header files and pkg-config manifest needed to build programs against
libpathrs.

%prep
%autosetup -p1 -a1
mkdir -p $HOME/.cargo/
mv registry $HOME/.cargo/

%build
# lld is required by upstream to link the symbol-versioned shared library.
# clang is used as the linker driver as it works with lld on all architectures.
# The upstream Makefile rewrites Cargo.toml for every crate-type, so it must not
# run in parallel. Only the shared library is shipped, skip the static one.
# make doesn't support _smp_mflags
make -j1 target/release/libpathrs.so \
    EXTRA_CARGO_FLAGS="--offline --locked --release" \
    EXTRA_RUSTC_FLAGS="-C linker=clang"

%install
./install.sh \
    DESTDIR=%{buildroot} \
    --prefix=%{_prefix} \
    --exec-prefix=%{_exec_prefix} \
    --includedir=%{_includedir} \
    --libdir=%{_libdir} \
    --disable-static

%ldconfig_scriptlets

%clean
rm -rf %{buildroot}

%files
%defattr(-,root,root,-)
%license LICENSE.MPL-2.0 LICENSE.LGPL-3.0 LICENSE.GPL-3.0 COPYING.md
%{_libdir}/%{name}.so.*

%files devel
%defattr(-,root,root,-)
%{_includedir}/pathrs.h
%{_libdir}/%{name}.so
%{_libdir}/pkgconfig/pathrs.pc

%changelog
* Mon Dec 21 2026 Mukul Sikka <mukul.sikka@broadcom.com> 0.2.7-0.1
- Initial version, required by runc for safe path resolution
