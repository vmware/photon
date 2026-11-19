%global build_if %{photon_subrelease} >= 93

Summary:        A collection of programs for manipulating patch files
Name:           patchutils
Version:        0.4.5
Release:        1%{?dist}
URL:            http://cyberelk.net/tim/software/patchutils
Group:          Development/Tools
Vendor:         VMware, Inc.
Distribution:   Photon

Source0: https://github.com/twaugh/patchutils/releases/download/%{version}/%{name}-%{version}.tar.xz

Source1: license.txt
%include %{SOURCE1}

BuildRequires:  pcre2-devel
BuildRequires:  perl
BuildRequires:  diffutils
BuildRequires:  patch

Requires:       diffutils
Requires:       patch

Provides:       bundled(gnulib)

Conflicts:      bash-completion < 2.17.0-4

%description
Patchutils is a small collection of programs that operate on patch files. It includes
filterdiff, interdiff, combinediff, lsdiff, grepdiff, fixcvsdiff, rediff, recountdiff,
splitdiff, unwrapdiff and editdiff.

%prep
%autosetup -p1

%build
%configure --disable-silent-rules
%make_build

%install
%make_install %{?_smp_mflags}

%check
%make_build check

%files
%defattr(-,root,root)
%license COPYING
%{_bindir}/*
%{_datadir}/bash-completion/completions/*

%changelog
* Wed Nov 18 2026 Brennan Lamoreaux <brennan.lamoreaux@broadcom.com> 0.4.5-1
- Add patchutils 0.4.5 for 5.0-93 and later
