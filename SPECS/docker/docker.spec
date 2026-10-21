%global build_if %{photon_subrelease} >= 91

%define network_required 1
%define debug_package %{nil}
%define __os_install_post %{nil}

# Must be in sync with package version
%define DOCKER_ENGINE_GITCOMMIT d47b472
%define DOCKER_CLI_GITCOMMIT 57d3ebd

%define gopath_comp_engine github.com/docker/docker
%define gopath_comp_cli github.com/docker/cli

Summary:        Docker
Name:           docker
Version:        29.10.2
Release:        2%{?dist}
URL:            http://docs.docker.com
Group:          Applications/File
Vendor:         VMware, Inc.
Distribution:   Photon

Source0: https://github.com/moby/moby/archive/refs/tags/docker-v%{version}.tar.gz

Source2: https://github.com/docker/cli/archive/refs/tags/docker-cli-%{version}.tar.gz

Source3:       docker-post19.service
Source4:       docker-post19.socket
Source5:       default-disable.preset

Source6: license.txt
%include %{SOURCE6}

BuildRequires:  systemd-devel
BuildRequires:  device-mapper-devel
BuildRequires:  btrfs-progs-devel
BuildRequires:  libseccomp-devel
BuildRequires:  libltdl-devel
BuildRequires:  libgcc-devel
BuildRequires:  glibc-devel
BuildRequires:  go >= 1.26.8
BuildRequires:  go-md2man
BuildRequires:  cmake
BuildRequires:  sed
BuildRequires:  jq
BuildRequires:  libapparmor-devel
BuildRequires:  libslirp-devel
BuildRequires:  slirp4netns
BuildRequires:  nftables-devel

Requires:       docker-engine = %{version}-%{release}
Requires:       docker-cli = %{version}-%{release}
# bash completion uses awk
Requires:       gawk
Requires:       tini

%description
Docker is an open source project to build, ship and run any application as a lightweight container.

%package        engine
Summary:        Docker Engine
# docker-init is bind-mounted into containers and exec'd as PID 1 there, so it
# must not depend on the container's libc. The dependency is versioned because
# tini-static first appears in tini-0.19.0-3; an unversioned one would let an
# older tini satisfy it and leave /usr/bin/docker-init dangling.
Requires:       tini-static >= 0.19.0-3
Requires:       libapparmor
Requires:       libseccomp
Requires:       libltdl
Requires:       device-mapper-libs
Requires:       systemd
Requires:       containerd
# 20.10 uses containerd v2 shim by default
Requires:       containerd-extras
Requires:       iptables
Requires(pre):  shadow

%description    engine
Docker is an open source project to build, ship and run any application as a lightweight container.

%package        cli
Summary:        Docker CLI
Requires:       libgcc
Requires:       glibc

%description    cli
Docker is an open source project to build, ship and run any application as a lightweight container.

%package        doc
Summary:        Documentation and vimfiles for docker
Requires:       %{name} = %{version}-%{release}

%description    doc
Documentation and vimfiles for docker

%package    rootless
Summary:    Rootless support for Docker
Requires:   slirp4netns
Requires:   libslirp
Requires:   fuse3
Requires:   rootlesskit
Requires:   %{name} = %{version}-%{release}
Requires:   dbus-user-session

%description    rootless
Rootless support for Docker.
Use dockerd-rootless.sh to run the daemon.
Use dockerd-rootless-setuptool.sh to setup systemd for dockerd-rootless.sh.

%prep
# Using autosetup is not feasible
%setup -q -c -n moby-docker-v%{version}
pushd moby-docker-v%{version}
%autopatch -p1
popd

mkdir -p "$(dirname "src/%{gopath_comp_engine}")" \
         "$(dirname "src/%{gopath_comp_cli}")" \
         bin

mv moby-docker-v%{version} src/%{gopath_comp_engine}

pushd src/%{gopath_comp_engine}
rm -f man/go.mod
popd

tar -xf %{SOURCE2}
mv cli-%{version} src/%{gopath_comp_cli}

# Remove files to handle unintended inclusions
find src/github.com/docker/docker/vendor \( -name "README.md" -o -name "LICENSE.docs" \) -type f -delete
find src/github.com/docker/cli/vendor \( -name "README.md" -o -name "LICENSE.docs" \) -type f -delete

pushd "src/%{gopath_comp_cli}"
cp vendor.mod go.mod
cp vendor.sum go.sum
popd

%build
export GOPATH="${PWD}"

CONTAINERD_MIN_VER="1.2.0-beta.1"
BUILDTIME="$(date -u --rfc-3339 ns | sed -e 's/ /T/')"
PLATFORM="Docker Engine - Community"
DEFAULT_PRODUCT_LICENSE="Community Engine"
ENGINE_IMAGE="engine-community"

# cli
pushd "src/%{gopath_comp_cli}"
  DISABLE_WARN_OUTSIDE_CONTAINER=1 \
  VERSION=%{version} \
  BUILDTIME="$BUILDTIME" \
  PLATFORM="$PLATFORM" \
  GITCOMMIT=%{DOCKER_CLI_GITCOMMIT} \
  make dynbinary manpages %{?_smp_mflags}
popd

# Don't use trimpath for now, see https://github.com/golang/go/issues/16860
# Ideally we should remove the RPM build prefixes (.../BUILD/src/...)

#BUILDFLAGS="-gcflags=all=-trimpath=$GOPATH -asmflags=all=-trimpath=$GOPATH"

# daemon
pushd "src/%{gopath_comp_engine}"
  VERSION=%{version} \
  DOCKER_GITCOMMIT=%{DOCKER_ENGINE_GITCOMMIT} \
  PRODUCT=docker \
  BUILDTIME="$BUILDTIME" \
  PLATFORM="$PLATFORM" \
  DEFAULT_PRODUCT_LICENSE="$DEFAULT_PRODUCT_LICENSE" \
  DOCKER_BUILDTAGS="seccomp selinux apparmor exclude_graphdriver_aufs" \
  ./hack/make.sh dynbinary
popd

jq -n \
  --arg platform "$PLATFORM" \
  --arg engine_image "$ENGINE_IMGE" \
  --arg containerd_min_ver "$CONTAINERD_MIN_VER" \
  --arg runtime "host_install" \
  '.platform = $platform | .engine_image = $engine_image | .containerd_min_version = $containerd_min_ver | .runtime = $runtime' \
  > distribution_based_engine.json

%install
install -d -m755 %{buildroot}%{_mandir}/man1
install -d -m755 %{buildroot}%{_mandir}/man5
install -d -m755 %{buildroot}%{_mandir}/man8
install -d -m755 %{buildroot}%{_bindir}
install -d -m755 %{buildroot}%{_unitdir}
install -d -m755 %{buildroot}%{_sharedstatedir}/docker-engine
install -d -m755 %{buildroot}%{_udevrulesdir}
install -d -m755 %{buildroot}%{_datadir}/bash-completion/completions

# install binary
install -p -m 755 src/%{gopath_comp_cli}/build/docker %{buildroot}%{_bindir}/docker
install -p -m 755 src/%{gopath_comp_engine}/bundles/dynbinary-daemon/dockerd %{buildroot}%{_bindir}/dockerd
install -p -m 755 src/%{gopath_comp_engine}/bundles/dynbinary-daemon/docker-proxy %{buildroot}%{_bindir}/docker-proxy

# install tini
ln -srv %{buildroot}%{_bindir}/tini-static %{buildroot}%{_bindir}/docker-init

# add init scripts
install -p -m 644 %{SOURCE3} %{buildroot}%{_unitdir}/docker.service
install -p -m 644 %{SOURCE4} %{buildroot}%{_unitdir}/docker.socket

# add docker-engine metadata
install -p -m 644 distribution_based_engine.json %{buildroot}%{_sharedstatedir}/docker-engine/distribution_based_engine.json

# add bash completions
install -p -m 644 src/%{gopath_comp_cli}/contrib/completion/bash/docker %{buildroot}%{_datadir}/bash-completion/completions/docker

# install manpages
install -p -m 644 src/%{gopath_comp_cli}/man/man1/*.1 %{buildroot}%{_mandir}/man1
install -p -m 644 src/%{gopath_comp_cli}/man/man5/*.5 %{buildroot}%{_mandir}/man5

# vimfiles are now upstream, no vim files installed

mkdir -p build-docs
for engine_file in AUTHORS CONTRIBUTING.md LICENSE MAINTAINERS NOTICE README.md; do
  cp "src/%{gopath_comp_engine}/$engine_file" "build-docs/engine-$engine_file"
done
for cli_file in AUTHORS LICENSE MAINTAINERS NOTICE README.md; do
  cp "src/%{gopath_comp_cli}/$cli_file" "build-docs/cli-$cli_file"
done

install -v -D -m 0644 %{SOURCE5} %{buildroot}%{_presetdir}/50-docker.preset

# docker-rootless
install -D -p -m 0755 %{_builddir}/moby-docker-v%{version}/src/github.com/docker/docker/contrib/dockerd-rootless.sh %{buildroot}%{_bindir}/dockerd-rootless.sh
install -D -p -m 0755 %{_builddir}/moby-docker-v%{version}/src/github.com/docker/docker/contrib/dockerd-rootless-setuptool.sh %{buildroot}%{_bindir}/dockerd-rootless-setuptool.sh

%pre engine
if [ $1 -gt 0 ] ; then
  # package upgrade scenario, before new files are installed

  # clear any old state
  rm -f %{_sharedstatedir}/rpm-state/docker-is-active > /dev/null 2>&1 || :

  # check if docker service is running
  if systemctl is-active docker.service > /dev/null 2>&1; then
    systemctl stop docker > /dev/null 2>&1 || :
    touch %{_sharedstatedir}/rpm-state/docker-is-active > /dev/null 2>&1 || :
  fi
fi

%preun engine
%systemd_preun docker.service

%post engine
if [ $1 -eq 1 ] ; then
  getent group docker >/dev/null || groupadd -r docker
fi
%systemd_post docker.service

%posttrans engine
if [ $1 -ge 0 ] ; then
  # package upgrade scenario, after new files are installed

  # check if docker was running before upgrade
  if [ -f %{_sharedstatedir}/rpm-state/docker-is-active ]; then
    systemctl start docker > /dev/null 2>&1 || :
    rm -f %{_sharedstatedir}/rpm-state/docker-is-active > /dev/null 2>&1 || :
  fi
fi

%clean
rm -rf %{buildroot}/*

%files
%defattr(-,root,root)

%files engine
%defattr(-,root,root)
%{_unitdir}/docker.service
%{_unitdir}/docker.socket
%{_presetdir}/50-docker.preset
%{_bindir}/docker-proxy
%{_bindir}/docker-init
%{_bindir}/dockerd
%{_sharedstatedir}/docker-engine/distribution_based_engine.json

%files cli
%defattr(-,root,root)
%{_bindir}/docker
%{_datadir}/bash-completion/completions/docker

%files doc
%defattr(-,root,root)
%doc build-docs/engine-AUTHORS build-docs/engine-CONTRIBUTING.md build-docs/engine-LICENSE build-docs/engine-MAINTAINERS build-docs/engine-NOTICE build-docs/engine-README.md
%doc build-docs/cli-LICENSE build-docs/cli-MAINTAINERS build-docs/cli-NOTICE build-docs/cli-README.md
%doc
%{_mandir}/man1/*
%{_mandir}/man5/*

%files rootless
%{_bindir}/dockerd-rootless.sh
%{_bindir}/dockerd-rootless-setuptool.sh

%changelog
* Thu Dec 31 2026 Daniel Casota <dcasota@gmail.com> 29.10.2-2
- Point docker-init at tini-static so --init works in non-glibc containers
* Mon Dec 21 2026 Vamsi Krishna Brahmajosyula <vamsi-krishna.brahmajosyula@broadcom.com> 29.10.2-1
- Upgrade to v29.10.2, fixes CVE-2026-92543, CVE-2026-92542, CVE-2026-93315, CVE-2026-93316,
- CVE-2026-93317, CVE-2026-93318, CVE-2026-93319, CVE-2026-93320, CVE-2026-93321, CVE-2026-93322,
- CVE-2026-93323, CVE-2026-93326, CVE-2026-116587, CVE-2026-116591, CVE-2026-115538,
- CVE-2026-115539, CVE-2026-135844, CVE-2026-135124, CVE-2026-115540, CVE-2026-97044,
- CVE-2026-97047, CVE-2026-147367, CVE-2026-147368, CVE-2026-147362, CVE-2026-147363,
- CVE-2026-147364, CVE-2026-147365, CVE-2026-147366, CVE-2026-147369, CVE-2026-148832
* Tue Oct 20 2026 Alexey Makhalov <alexey.makhalov@broadcom.com> 29.8.0-2
- Bump version as a part of go upgrade
* Thu Sep 10 2026 Guruswamy Basavaiah <guruswamy.basavaiah@broadcom.com> 29.8.0-1
- Upgrade to v29.8.0
* Sat Jul 11 2026 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 29.5.3-2
- Remove unnecessary requires
- Don't delete group post uninstall
* Mon Jun 15 2026 Guruswamy Basavaiah <guruswamy.basavaiah@broadcom.com> 29.5.3-1
- Upgrade to v29.5.3
* Fri May 22 2026 Mukul Sikka <mukul.sikka@broadcom.com> 29.5.2-1
- Upgrade to v29.5.2
* Thu May 21 2026 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 29.4.1-3
- Build docker-rootless with fuse3
* Fri May 15 2026 Vamsi Krishna Brahmajosyula <vamsi-krishna.brahmajosyula@broadcom.com> 29.4.1-2
- Extended to build for subrelease 91 and above
* Tue Apr 21 2026 Guruswamy Basavaiah <guruswamy.basavaiah@broadcom.com> 29.4.1-1
- Version upgrade
* Tue Apr 14 2026 Mukul Sikka <mukul.sikka@broadcom.com> 29.2.1-4
- Fix CVE-2026-33186
* Sat Apr 11 2026 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 29.2.1-3
- Fix requires
* Thu Mar 12 2026 Guruswamy Basavaiah <guruswamy.basavaiah@broadcom.com> 29.2.1-2
- Version bump for removing lzo support in docker
* Tue Feb 24 2026 Guruswamy Basavaiah <guruswamy.basavaiah@broadcom.com> 29.2.1-1
- Upgrade to version 29.2.1
* Tue Feb 24 2026 Oliver Kurth <oliver.kurth@broadcom.com> 28.2.2-7
- Add missing shadow dependency for user creation
* Fri Feb 13 2026 Guruswamy Basavaiah <guruswamy.basavaiah@broadcom.com> 28.2.2-6
- Bump up version as a part of containerd upgrade to 2.2.1
* Fri Feb 13 2026 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 28.2.2-5
- Bump version as a part of go upgrade
* Thu Feb 12 2026 Guruswamy Basavaiah <guruswamy.basavaiah@broadcom.com> 28.2.2-4
- Bump up version as a part of runc upgrade to v1.4.0
* Mon Nov 17 2025 Mukul Sikka <mukul.sikka@broadcom.com> 28.2.2-3
- Bump up version as a part of containerd upgrade
* Mon Nov 10 2025 Mukul Sikka <mukul.sikka@broadcom.com> 28.2.2-2
- Bump up version as a part of runc upgrade
* Tue Oct 14 2025 Mukul Sikka <mukul.sikka@broadcom.com> 28.2.2-1
- Upgrade to v28.2.2
* Thu Oct 09 2025 Mukul Sikka <mukul.sikka@broadcom.com> 27.3.1-8
- Bump version as a part of go upgrade
* Wed Jul 30 2025 Shivani Agarwal <shivani.agarwal@broadcom.com> 27.3.1-7
- Remove unintended license for SRP compliance
* Fri Jul 18 2025 Mukul Sikka <mukul.sikka@broadcom.com> 27.3.1-6
- Bump version as a part of jq upgrade
* Mon Apr 21 2025 Harinadh Dommaraju <Harinadh.Dommaraju@broadcom.com> 27.3.1-5
- Make tini a separate package
* Fri Jan 10 2025 Vamsi Krishna Brahmajosyula <vamsi-krishna.brahmajosyula@broadcom.com> 27.3.1-4
- Fix go input dependencies which have Capital letters in name.
* Wed Jan 08 2025 Vamsi Krishna Brahmajosyula <vamsi-krishna.brahmajosyula@broadcom.com> 27.3.1-3
- Release bump for network_required packages
* Thu Dec 12 2024 Guruswamy Basavaiah <guruswamy.basavaiah@broadcom.com> 27.3.1-2
- Release bump for SRP compliance
* Mon Nov 25 2024 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 27.3.1-1
- Upgrade to v27.3.1
* Thu Nov 21 2024 Prashant S Chauhan <prashant.singh-chauhan@broadcom.com> 27.2.0-1
- Update to 27.2.0
* Thu Oct 24 2024 Prashant S Chauhan <prashant.singh-chauhan@broadcom.com> 24.0.9-1
- Update to 24.0.9, Fixes CVE-2024-24557
* Thu Sep 19 2024 Mukul Sikka <mukul.sikka@broadcom.com> 24.0.5-9
- Bump version as a part of go upgrade
* Fri Jul 12 2024 Mukul Sikka <mukul.sikka@broadcom.com> 24.0.5-8
- Bump version as a part of go upgrade
* Thu Jun 20 2024 Mukul Sikka <msikka@vmware.com> 24.0.5-7
- Bump version as a part of go upgrade
* Fri Mar 29 2024 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 24.0.5-6
- Add iptables to docker-engine requires
* Thu Feb 22 2024 Mukul Sikka <msikka@vmware.com> 24.0.5-5
- Bump version as a part of go upgrade
* Tue Nov 21 2023 Piyush Gupta <gpiyush@vmware.com> 24.0.5-4
- Bump up version to compile with new go
* Wed Oct 11 2023 Piyush Gupta <gpiyush@vmware.com> 24.0.5-3
- Bump up version to compile with new go
* Mon Sep 18 2023 Piyush Gupta <gpiyush@vmware.com> 24.0.5-2
- Bump up version to compile with new go
* Thu Jul 20 2023 Piyush Gupta <gpiyush@vmware.com> 24.0.5-1
- Upgrade to 24.0.5.
* Thu Jun 22 2023 Piyush Gupta <gpiyush@vmware.com> 23.0.2-4
- Bump up version to compile with new go
* Fri May 19 2023 Piyush Gupta <gpiyush@vmware.com> 23.0.2-3
- Bump up version to compile with containerd upgrade
* Wed May 03 2023 Piyush Gupta <gpiyush@vmware.com> 23.0.2-2
- Bump up version to compile with new go
* Thu Mar 30 2023 Prashant S Chauhan <psinghchauha@vmware.com> 23.0.2-1
- Update to 23.0.2, Add libapparmor as requires
* Fri Mar 24 2023 Prashant S Chauhan <psinghchauha@vmware.com> 23.0.1-2
- Add apparmor-profiles as Requires, fixes apparmor profile not applied
* Fri Mar 10 2023 Prashant S Chauhan <psinghchauha@vmware.com> 23.0.1-1
- Update to 23.0.1
* Thu Mar 09 2023 Piyush Gupta <gpiyush@vmware.com> 20.10.14-9
- Bump up version to compile with new go
* Sat Feb 11 2023 Shreenidhi Shedi <sshedi@vmware.com> 20.10.14-8
- Bump version as a part of rootlesskit upgrade
* Thu Jan 19 2023 Shreenidhi Shedi <sshedi@vmware.com> 20.10.14-7
- Add dbus-user-session to requires
* Thu Nov 24 2022 Shreenidhi Shedi <sshedi@vmware.com> 20.10.14-6
- Bump version as a part of containerd upgrade
* Mon Nov 21 2022 Piyush Gupta <gpiyush@vmware.com> 20.10.14-5
- Bump up version to compile with new go
* Wed Oct 26 2022 Piyush Gupta <gpiyush@vmware.com> 20.10.14-4
- Bump up version to compile with new go
* Sun Jul 10 2022 Shreenidhi Shedi <sshedi@vmware.com> 20.10.14-3
- Add seperate package for rootlesskit & add proper conflicts.
* Tue May 10 2022 Shreenidhi Shedi <sshedi@vmware.com> 20.10.14-2
- Add docker-rootless support
* Wed Apr 27 2022 Shreenidhi Shedi <sshedi@vmware.com> 20.10.14-1
- Initial packaging of 20.10
