%global build_if %{photon_subrelease} >= 91
%global security_hardening none
%global __cmake_in_source_build 0

# SBAT generation of "linux.photon" component
%define linux_photon_generation 1

# Do not add unique suffix to *.ko.debug files
# If _unique_debug_names defined, then __debug_install_post expands
# *.ko to *.ko-<version>-<release>.<arch>.debug.
# Undefining this option keeps filenames simple: *.ko.debug.
# This is what crash utility is looking for.
%undefine _unique_debug_names

%ifarch x86_64
%define arch x86_64
%define archdir x86

# Set this flag to 0 to build without canister
%global fips 1
%endif

%ifarch aarch64
%define arch arm64
%define archdir arm64
%global fips 0
%endif

# The esx flavour never builds the canister itself, it always links against the
# prebuilt canister object file. Mirror linux.spec's derived flag model so the
# shared canister_config.inc behaves identically for both flavours.
%if 0%{?fips}
%global canister_build 0
%global canister_usage 1
%else
%global canister_build 0
%global canister_usage 0
%endif

Summary:        Kernel
Name:           linux-esx
Version:        6.12.123
Release:        8%{?dist}
URL:            http://www.kernel.org
Group:          System Environment/Kernel
Vendor:         VMware, Inc.
Distribution:   Photon

%define uname_r %{version}-%{release}-esx
%define _modulesdir /lib/modules/%{uname_r}

Source0:        http://www.kernel.org/pub/linux/kernel/v6.x/linux-%{version}.tar.xz
Source1:        config-esx_%{_arch}
Source2:        initramfs.trigger
# contains pre, postun, filetriggerun tasks
Source3:        scriptlets.inc
Source4:        check_for_config_applicability.inc
# shared canister/.config handling, also included by linux.spec
Source5:        canister_config.inc

Source19:       spec_install_post.inc

Source20:       %{name}-dracut.conf

Source21:       photon_km_2025.pem
%ifarch x86_64
# Secure Boot
Source25:       linux-sbat.csv.in
%endif

Source30: Makefile.viomem
Source31: viomem.c

Source42: license-esx.txt
%include %{SOURCE42}

%if 0%{?fips}
%define jent_name photon-jitterentropy-v6.12
%define jent_rel_ver 3
Source10000:       %{jent_name}-%{jent_rel_ver}.tar.gz

Source10001: jitterentropy_canister_wrapper.c
Source10002: jitterentropy_canister_wrapper.h
Source10003: jitterentropy_canister_wrapper_asm.S

%define fips_canister_version 6.12.60-18.2.ph5
%define ExtraBuildRequiresSansSnapshot linux-fips-canister = %{fips_canister_version}
BuildRequires:       linux-fips-canister = %{fips_canister_version}

Source10101: fips_canister_wrapper.c
Source10102: fips_canister_wrapper.h
Source10104: fips_canister_wrapper_common.h
Source10105: fips_canister_wrapper_internal.h
Source10106: fips_canister_wrapper_internal.c

Source10300: jitterentropy_rng_proxy.c
%endif

Source10301: kernel_cve_patches.inc

# common [0..49]
Patch0: confdata-format-change-for-split-script.patch
Patch1: net-Double-tcp_mem-limits.patch
Patch2: SUNRPC-xs_bind-uses-ip_local_reserved_ports.patch
Patch3: 9p-transport-for-9p.patch
Patch4: 9p-trans_fd-extend-port-variable-to-u32.patch
Patch5: vsock-delay-detach-of-QP-with-outgoing-data-59.patch
# RDRAND-based RNG driver to enhance the kernel's entropy pool:
Patch6: 0001-hwrng-rdrand-Add-RNG-driver-based-on-x86-rdrand-inst.patch
Patch7: 0001-cgroup-v1-cgroup_stat-support.patch
# Expose Photon kernel macros to identify kernel flavor and version
Patch9:  0001-kbuild-Makefile-Introduce-macros-to-distinguish-Phot.patch
Patch10: 0002-linux-esx-Makefile-Add-kernel-flavor-info-to-the-gen.patch
Patch12: 9p-support-for-local-file-lock.patch
Patch13: 0001-fork-add-sysctl-to-disallow-unprivileged-CLONE_NEWUS.patch
# Out-of-tree patches from AppArmor:
Patch14: 0001-apparmor-patch-to-provide-compatibility-with-v2.x-ne.patch
Patch15: 0002-apparmor-af_unix-mediation.patch
Patch17: Performance-over-security-model.patch
# Enable AUXILIARY BUS, to make building other out-of-tree intel NIC drivers easier
Patch19: 0001-Enable-AUXILIARY_BUS-by-default.patch

#VTAR/VTARFS
Patch20: 0001-fs-VTAR-archive-to-TPMFS-extractor.patch
Patch21: 0001-fs-A-new-VTARFS-file-system-to-mount-VTAR-archive.patch
#TARFS
Patch22: 0001-fs-TARFS-file-system-to-mount-TAR-archive.patch
#initrd newca
Patch23: 0001-initramfs-support-for-page-aligned-format-newca.patch
Patch24: 0001-NEWCA-make-initrd-pages-immutable.patch

# Upstream fix to properly handle PNP0C01/PNP0C02 device.
Patch25: 0001-ACPI-PNP-Drop-PNP0C01-and-PNP0C02-from-acpi_pnp_devi.patch

Patch29: 0001-randomize_kstack-Unify-random-source-across-arches.patch

# Patches for ptp_vmw
Patch30: 0001-ptp-ptp_vmw-Implement-PTP-clock-adjustments-ops.patch
Patch31: 0002-ptp-ptp_vmw-Add-module-param-to-probe-device-using-h.patch

Patch32: 0001-alloc_tag-avoid-current-alloc_tag-manipulations-when.patch

# sched_info_enqueue: don't update last_queued on delayed migration
Patch33: 0001-sched_info_enqueue-don-t-update-last_queued-on-delay.patch

# Improve small copy_to/from_user performance on CPUs without FSRM
Patch34: 0001-x86-bring-back-unrolled-loop-for-small-sizes-without.patch
Patch35: 0001-x86-only-clobber-registers-in-the-unrolled-case.patch
# sched/debug: Fix avg_vruntime() usage
Patch36: 0001-sched-debug-Fix-avg_vruntime-usage.patch

%ifarch x86_64
# VMW: [50..59]
Patch50: x86-vmware-Log-kmsg-dump-on-panic.patch
Patch51: x86-vmware-Support-steal-time-clock-for-encrypted-gu.patch
# Report guest crash to vmware hypervisor
Patch52: 0001-x86-report-guest-crash-to-vmware-hypervisor.patch

# SEV on VMware
Patch53: 0079-x86-sev-es-Disable-BIOS-ACPI-RSDP-probing-if-SEV-ES-.patch
Patch54: 0080-x86-boot-Enable-vmw-serial-port-via-Super-I-O.patch
Patch55: 0001-x86-boot-unconditional-preserve-CR4.MCE.patch
# TODO: Review: Patch602: 0081-x86-sev-es-Disable-use-of-WP-via-PAT-for-__sme_early.patch
Patch56: 0001-x86-vmware-Redefine-the-macro-of-CPUID_VMWARE.patch

# Secure Boot and Kernel Lockdown
Patch57: 0001-kernel-lockdown-when-UEFI-secure-boot-enabled.patch
Patch58: 0002-Add-.sbat-section.patch
# NOTE: linux-esx does not support kexec, omitting SBAT verify logic.
# CONFIG_SECURITY_SBAT_VERIFY=y
# Patch58: 0003-Verify-SBAT-on-kexec.patch
#external-entropy
Patch59: 0001-external_entropy-Enable-External-Entropy-support.patch
Patch60: 07-vmware-only.patch
%endif

# linux-esx [60..89]
Patch61: init-do_mounts-recreate-dev-root.patch
Patch62: serial-8250-do-not-probe-U6-16550A-fifo-size.patch
Patch63: 01-clear-linux.patch
Patch64: 02-pci-probe.patch
Patch65: poweroff-without-firmware.patch
Patch66: 04-quiet-boot.patch
Patch67: 05-pv-ops-clocksource.patch
Patch68: 0001-Remove-OOM_SCORE_ADJ_MAX-limit-check.patch
Patch69: halt-on-panic.patch
Patch70: x86-probe_roms-Skip-OpROM-probing-if-running-as-VMwa.patch
Patch71: revert-x86-entry-Align-entry-text-section-to-PMD-boundary.patch

%if 0%{?vmxnet3_sw_timestamp}
Patch72: 0009-esx-vmxnet3-software-timestamping.patch
%endif

# vmxnet3
Patch73: 0001-vmxnet3_support_higher_link_speeds_from_vmxnet3_v9.patch

# initialize MMCONFIG
Patch75: 0001-initialize-MMCONFIG-if-already-not-initialized.patch
Patch76: 0001-MMIO_should_have_more_priority_then_IO.patch
Patch77: 0001-Avoid-extra-scanning-for-peer-host-bridges.patch

# Hotplug support without firmware
Patch80: 0001-vmw_extcfg-hotplug-without-firmware-support.patch
Patch81: 0002-vmw_extcfg-hotplug-without-firmware-support.patch
Patch82: 0003-vmw_extcfg-hotplug-without-firmware-support.patch

# Drain per-CPU page caches after boot-time memory frees, so
# /proc/meminfo reports settled numbers from the first read
Patch83: 0001-init-main.c-drain-per-CPU-page-caches-after-boot-tim.patch

# SBX driver
Patch85: 0001-Adding-SBX-kernel-driver.patch

%ifarch x86_64
#SBX DTLS driver
Patch86: 0001-linux-esx-Add-SBX-DTLS-kernel-module.patch
%endif

# Backward compatibility
%if "%{dist}" == ".ph5"
Patch91: 0001-block-Fix-validation-of-ioprio-level.patch
%endif

%ifarch x86_64
# Intel TDX patches
Patch100: 0001-x86-tdx-Export-decompression-time-TDX-detection-code.patch
Patch101: 0002-x86-early_serial_console-Paravirtualize-VMware-hyper.patch
Patch102: 0003-x86-boot-Skip-ACPI-RSDP-probing-on-TDX.patch
Patch103: 0004-x86-coco-Move-snp_dmi_setup-function-to-common-code.patch
Patch104: 0005-x86-tdx-Avoid-scanning-ROM-regions-during-boot.patch
Patch105: 0006-x86-vmware-Parse-MP-tables-for-confidential-guests-o.patch
Patch106: 0007-x86-vmware-Parse-MPWK-mailbox-in-TDX-VMs-without-UEF.patch
%endif

# CVE patches — see kernel_cve_patches.inc (range 3000–3999)
%include %{SOURCE10301}

# aarch64 [200..219]
%ifarch aarch64
Patch200: 0001-x86-hyper-generalize-hypervisor-type-detection.patch
Patch201: 0002-arm64-Generic-hypervisor-type-detection-for-arm64.patch
Patch202: 0003-arm64-VMware-hypervisor-detection.patch
Patch203: 0004-arm64-kmsg-dumper-for-VMware-hypervisor.patch
Patch204: 0005-scsi-vmw_pvscsi-add-arm64-support.patch
Patch205: 0006-vmxnet3-build-only-for-x86-and-arm64.patch
Patch206: 0005-vmw_balloon-add-arm64-support.patch
Patch207: 0001-vmw_vmci-arm64-support-memory-ordering.patch
# Report guest crash to vmware hypervisor
Patch208: 0001-arm64-report-guest-crash-to-vmware-hypervisor.patch
%endif

# 9p: [300..350]
Patch300: 0001-fs-9p-Add-opt_metaonly-cache-option.patch
# Patch301: 0002-p9fs_dir_readdir-offset-support.patch
Patch303: 0003-Enable-cache-loose-for-vdfs-9p.patch
Patch304: 0004-Ensure-seekdir-take-effect-when-entries-in-readdir-b.patch
Patch305: 0005-Initialize-fid-iounit-during-creation-of-p9_fid.patch
Patch307: 0006-fscache-Only-fetch-attr-from-inode-cache-when-cache-.patch
Patch308: 0007-9p-fscache-Make-dcache-work-with-case-insensitive-vo.patch
Patch309: 0008-9p-fscache-Ensure-consistent-blksize-is-returned-fro.patch

# Only LKCM/JENT related patches below
# Jitterentropy support and FIPS compliance
Patch10000: 0001-New-memsize-options-for-jent.patch
%if 0%{?fips}
Patch10001: 0001-jitterentropy-Makefile-changes.patch
# Patch to remove urandom usage in rng module
Patch10002: 0001-FIPS-crypto-rng-Jitterentropy-RNG-as-the-only-RND-source.patch
# Disable md5 algorithm for sctp if fips is enabled.
Patch10003: 0001-disable-md5-and-sha1-algorithms-for-sctp-if-fips-is-enabled.patch
# Mark ECB as Internal algorithm if fips is enabled.
Patch10004: 0001-crypto-ecb-Set-ecb-alg-flag-as-Internal.patch
Patch10050: 0001-jitterentropy-Defer-jent_mod_init-in-non-fips-boot.patch

# Below patches are common for canister_usage and canister_build flags
Patch10101: 0001-FIPS-canister-binary-usage.patch
Patch10102: 0002-algapi.c-honor-fcw_skip_tests.patch
Patch10103: 0003-tcrypt-align-to-LKCM.patch
Patch10104: 0004-scripts-kallsyms-Extra-kallsyms-parsing.patch
# Move rsa-pkcs1pad encrypt and decrypt functions outside canister
Patch10106: 0006-crypto-Disable-rsa-pkcs1pad-encrypt-decrypt-in-FIPS-.patch
# Add internal_iv field for aead_request
Patch10107: 0007-aead-add-internal_iv-field.patch
Patch10108: 0008-FIPS-Mark-structure-field-differences-between-kernel.patch
Patch10109: 0009-aead_geniv_ctx-drop-lock-field.patch
Patch10110: 0010-Move-crypto_inc-to-lib-crypto-utils.c.patch
Patch10111: 0001-crypto-Moving-rfc4543-out-of-canister-boundry.patch
# Make lib/digsig to use lib SHA1 instead of crypto shash API
# [10112..10116]
Patch10112: 0001-crypto-x86-sha1-Rename-conflicting-symbol.patch
Patch10113: 0002-lib-crypto-sha1-Rename-sha1_init-to-sha1_init_raw.patch
Patch10114: 0003-lib-crypto-sha1-Add-SHA-1-library-functions.patch
Patch10115: 0001-lib-digsig-Use-SHA-1-library-instead-of-crypto_shash.patch
Patch10116: 0001-crypto-sha1_generic-Renaming-sha1_final.patch
# Track internal/external jitterentropy rng requests
Patch10117: 0001-crypto-track-external-requests-to-jitterentropy_rng.patch
# make ima to use lib SHA1 instead of crypto shash API
Patch10118: 0001-linux-ima-Use-lib-sha1-instead-of-crypto-shash.patch

# FIPS canister plugins
Patch10200: 0001-Compile-GCC-plugins-for-FIPS-canister.patch
Patch10201: 0002-Build-with-FIPS-Canister-GCC-plugins.patch
Patch10202: 0003-Introduce-FIPS-canister-plugins.patch
Patch10203: 0004-FIPS-Canister-Plugins-Add-self-tests.patch
Patch10204: 0001-Canister-GCC-Plugins-Implement-type-check.patch
Patch10205: 0001-fips-canister-plugins-don-t-compare-offsets-of-pad-f.patch

# Compile and inject jitterentropy rng proxy
Patch10300: 0001-compile-jitterentropy-rng-proxy.patch
Patch10301: 0001-change-jitterentropy_rng-driver-name.patch
%endif

BuildRequires: bc
BuildRequires: mpc-devel
BuildRequires: kbd
BuildRequires: kmod-devel
BuildRequires: glib-devel
BuildRequires: libmspack-devel
BuildRequires: Linux-PAM-devel
BuildRequires: openssl-devel
BuildRequires: procps-ng-devel
BuildRequires: lz4
BuildRequires: elfutils-libelf-devel
BuildRequires: bison
BuildRequires: elfutils-devel
BuildRequires: dwarves-devel
BuildRequires: libtraceevent-devel
BuildRequires: clang-devel
BuildRequires: readline-devel
%if 0%{?fips}
BuildRequires: gcc >= 12.2.0-6
%endif

# Requirements for signing artifacts
%if "%{?signing_script}" != ""
%ifarch x86_64
%define network_required 1
BuildRequires:  ca-certificates-pki
BuildRequires:  python3-requests
%endif
%endif

Requires: kmod
Requires: filesystem
Requires(pre):    coreutils
Requires(preun):  coreutils
Requires(post):   coreutils
Requires(postun): coreutils

%description
The Linux kernel build for GOS for VMware hypervisor.
# Enable post FIPS certification
%if 0
This kernel is FIPS certified.
%endif
%if 0%{?vmxnet3_sw_timestamp}
- vmxnet3 with software timestamping enabled
%endif

%package devel
Summary:       Kernel Dev
Group:         System Environment/Kernel
Requires:      python3 gawk dwarves-devel
Requires:      %{name} = %{version}-%{release}
%description devel
The Linux package contains the Linux kernel dev files

%package docs
Summary:       Kernel docs
Group:         System Environment/Kernel
Requires:      python3
Requires:      %{name} = %{version}-%{release}
%description docs
The Linux package contains the Linux kernel doc files

%prep
# Using autosetup is not feasible
%setup -q -n linux-%{version}

# Apply CVE patches first
%autopatch -p1 -m3000 -M3999

# common
%autopatch -p1 -m0 -M49

%ifarch x86_64
# VMW x86
%autopatch -p1 -m50 -M60
%endif

# linux-esx
%autopatch -p1 -m61 -M89

# Backward compatibility
%if "%{dist}" == ".ph5"
%autopatch -p1 -m91 -M91
%endif

%ifarch x86_64
# Intel TDX patches
%autopatch -p1 -m100 -M109

%endif

%ifarch aarch64
# aarch64 patches
%autopatch -p1 -m200 -M219
%endif

# 9P
%autopatch -p1 -m300 -M309

# prep for viomem out-of-tree module
mkdir -p ../viomem
pushd ../viomem
cp %{SOURCE30} Makefile
cp %{SOURCE31} .
popd

# Jitterentropy support and FIPS compliance
%autopatch -p1 -m10000 -M10000

%if 0%{?fips}

# Using autosetup is not feasible
%setup -q -T -D -b 10000 -n linux-%{version}

cp -rf ../%{jent_name}/ crypto/
rm crypto/jitterentropy-kcapi.c
pushd crypto/%{jent_name}
%autopatch -p1 -m10050 -M10050
popd
mv crypto/%{jent_name}/jitterentropy-kcapi.c crypto/jitterentropy-kcapi.c
cp %{SOURCE10001} crypto/%{jent_name}/
cp %{SOURCE10002} crypto/%{jent_name}/
cp %{SOURCE10003} crypto/%{jent_name}/

install %{SOURCE10101} crypto/
install %{SOURCE10102} crypto/
install %{SOURCE10104} crypto/
install %{SOURCE10105} crypto/
install %{SOURCE10106} crypto/
install %{SOURCE10300} crypto/

%autopatch -p1 -m10001 -M10004
%autopatch -p1 -m10101 -M10118
# FIPS canister plugins
%autopatch -p1 -m10200 -M10205
# Jitterentropy proxy
%autopatch -p1 -m10300 -M10301
%endif

%make_build mrproper
cp %{SOURCE1} .config
cp %{SOURCE21} photon-cert-bundle.pem

sed -i 's/CONFIG_LOCALVERSION="-esx"/CONFIG_LOCALVERSION="-%{release}-esx"/' .config

%if 0%{?photon_subrelease} >= 91
# Update toolchain config for gcc 12.5.0 and binutils 2.46.1
sed -i 's/CONFIG_CC_VERSION_TEXT="gcc (GCC) 12.2.0"/CONFIG_CC_VERSION_TEXT="gcc (GCC) 12.5.0"/' .config
sed -i 's/CONFIG_GCC_VERSION=120200/CONFIG_GCC_VERSION=120500/' .config
sed -i 's/CONFIG_AS_VERSION=23900/CONFIG_AS_VERSION=24601/' .config
sed -i 's/CONFIG_LD_VERSION=23900/CONFIG_LD_VERSION=24601/' .config
sed -i 's/CONFIG_GCC_ASM_GOTO_OUTPUT_BROKEN=y/CONFIG_CC_HAS_ASM_GOTO_OUTPUT=y\nCONFIG_CC_HAS_ASM_GOTO_TIED_OUTPUT=y/' .config
# binutils >= 2.46.1 (used from sr92) supports RELR; make olddefconfig auto-enables these, add them explicitly to avoid config drift
%ifarch aarch64
sed -i '/CONFIG_CC_HAS_ASM_GOTO_TIED_OUTPUT=y/a CONFIG_TOOLS_SUPPORT_RELR=y' .config
sed -i '/CONFIG_ARCH_HAS_RELR=y/a CONFIG_RELR=y' .config
%endif
%endif

%if 0%{?fips}
tar -xvf /usr/lib/fips-canister/fips-canister-%{fips_canister_version}.tar.bz2
# fips_canister.o is mentioned in obj-y. So, Makefile.modpost expects
# corresponding .cmd file. Empty content is ok, since we are not going
# to rebuild it.
touch crypto/.fips_canister.o.cmd
%else
sed -i "s/# CONFIG_CRYPTO_JITTERENTROPY_MEMSIZE_2 is not set/CONFIG_CRYPTO_JITTERENTROPY_MEMSIZE_2=y/" .config
sed -i "s/CONFIG_CRYPTO_JITTERENTROPY_MEMSIZE_32=y/# CONFIG_CRYPTO_JITTERENTROPY_MEMSIZE_32 is not set/" .config

sed -i "s/CONFIG_CRYPTO_JITTERENTROPY_MEMORY_BLOCKS=128/CONFIG_CRYPTO_JITTERENTROPY_MEMORY_BLOCKS=64/" .config
sed -i "s/CONFIG_CRYPTO_JITTERENTROPY_MEMORY_BLOCKSIZE=256/CONFIG_CRYPTO_JITTERENTROPY_MEMORY_BLOCKSIZE=32/" .config
%endif
%dnl canister/.config handling, shared with linux.spec
%include %{SOURCE5}
%ifarch x86_64
sed -e "s,@@NAME@@,%{name},g" \
    -e "s,@@VERSION_RELEASE@@,%{version}-%{release},g" \
    -e "s,@@LINUX_PH_GEN@@,%{linux_photon_generation},g" \
    %{SOURCE25} > linux-sbat.csv
%endif

%include %{SOURCE4}

%build
%make_build KBUILD_BUILD_VERSION="1-photon" \
    KBUILD_BUILD_HOST="photon" ARCH=%{arch}

# build viomem module
bldroot="${PWD}"
pushd ../viomem
%make_build -C ${bldroot} M="${PWD}" modules
popd

%install
install -vdm 755 %{buildroot}%{_sysconfdir}
install -vdm 755 %{buildroot}/boot
install -vdm 755 %{buildroot}%{_docdir}/linux-%{uname_r}
install -vdm 755 %{buildroot}%{_usrsrc}/linux-headers-%{uname_r}

%make_build ARCH=%{arch} \
        INSTALL_MOD_PATH=%{buildroot} \
        modules_install

%ifarch x86_64
install -vm 644 arch/%{archdir}/boot/bzImage %{buildroot}/boot/vmlinuz-%{uname_r}
%if "%{?signing_script}" != ""
%{signing_script} --file_type pe \
      --config_file %{signing_params} \
      --auth_file %{signing_auth} \
      --artifact %{buildroot}/boot/vmlinuz-%{uname_r}
%endif
%endif

%ifarch aarch64
install -vm 644 arch/%{archdir}/boot/Image %{buildroot}/boot/vmlinuz-%{uname_r}
%endif

install -vm 400 System.map %{buildroot}/boot/System.map-%{uname_r}
install -vm 644 .config %{buildroot}/boot/config-%{uname_r}
cp -r Documentation/* %{buildroot}%{_docdir}/linux-%{uname_r}

# install viomem module
bldroot="${PWD}"
pushd ../viomem
%make_build -C ${bldroot} M="${PWD}" INSTALL_MOD_PATH=%{buildroot} \
    INSTALL_MOD_DIR=extra \
    modules_install
popd

%if 0%{?_enable_debug_packages}
install -vdm 755 %{buildroot}%{_libdir}/debug/%{_modulesdir}
install -vm 644 vmlinux %{buildroot}%{_libdir}/debug/%{_modulesdir}/vmlinux-%{uname_r}
%endif

# TODO: noacpi acpi=off noapic pci=conf1,nodomains pcie_acpm=off pnpacpi=off
cat > %{buildroot}/boot/linux-%{uname_r}.cfg << "EOF"
# GRUB Environment Block
photon_cmdline=init=/lib/systemd/systemd rcupdate.rcu_expedited=1 rw systemd.show_status=0 quiet noreplace-smp cpu_init_udelay=0
photon_linux=vmlinuz-%{uname_r}
photon_initrd=initrd.img-%{uname_r}
EOF

# Cleanup dangling symlinks
rm -f %{buildroot}%{_modulesdir}/source \
      %{buildroot}%{_modulesdir}/build

# create /use/src/linux-headers-*/ content
find . -name Makefile* -o -name Kconfig* -o -name *.pl | \
    xargs sh -c 'cp --parents "$@" %{buildroot}%{_usrsrc}/linux-headers-%{uname_r}' copy

find arch/%{archdir}/include include scripts -type f | \
    xargs sh -c 'cp --parents "$@" %{buildroot}%{_usrsrc}/linux-headers-%{uname_r}' copy

find $(find arch/%{archdir} -name include -o -name scripts -type d) -type f | \
    xargs sh -c 'cp --parents "$@" %{buildroot}%{_usrsrc}/linux-headers-%{uname_r}' copy

find arch/%{archdir}/include Module.symvers include scripts -type f | \
    xargs sh -c 'cp --parents "$@" %{buildroot}%{_usrsrc}/linux-headers-%{uname_r}' copy

%ifarch x86_64
# CONFIG_STACK_VALIDATION=y requires objtool to build external modules
install -vsm 755 tools/objtool/{objtool,fixdep} \
    %{buildroot}%{_usrsrc}/linux-headers-%{uname_r}/tools/objtool/
%endif

# copy .config manually to be where it's expected to be
cp .config %{buildroot}%{_usrsrc}/linux-headers-%{uname_r}
# Symlink to the build folder
ln -sfv "%{_usrsrc}/linux-headers-%{uname_r}" "%{buildroot}%{_modulesdir}/build"
find %{buildroot}/lib/modules -name '*.ko' -print0 | xargs -0 chmod u+x

mkdir -p %{buildroot}%{_modulesdir}/dracut.conf.d/
cp -p %{SOURCE20} %{buildroot}%{_modulesdir}/dracut.conf.d/%{name}.conf

%include %{SOURCE2}
%include %{SOURCE3}
%include %{SOURCE19}

%post
/sbin/depmod -a %{uname_r}
ln -sf linux-%{uname_r}.cfg /boot/photon.cfg

%files
%defattr(-,root,root)
/boot/System.map-%{uname_r}
/boot/config-%{uname_r}
/boot/vmlinuz-%{uname_r}
%config(noreplace) /boot/linux-%{uname_r}.cfg
%{_modulesdir}/*
%exclude %{_modulesdir}/build

%config(noreplace) %{_modulesdir}/dracut.conf.d/%{name}.conf

%files docs
%defattr(-,root,root)
%{_docdir}/linux-%{uname_r}/*

%files devel
%defattr(-,root,root)
%{_modulesdir}/build
%{_usrsrc}/linux-headers-%{uname_r}

%changelog
* Thu Dec 31 2026 Daniel Casota <dcasota@gmail.com> 6.12.123-8
- Share canister/.config handling via canister_config.inc
* Wed Dec 30 2026 Guruswamy Basavaiah <guruswamy.basavaiah@broadcom.com> 6.12.123-7
- Fixes CVE-2026-74314
* Thu Dec 24 2026 Ankit Jain <ankit-aj.jain@broadcom.com> 6.12.123-6
- Fixes CVE-2026-98815
* Wed Dec 23 2026 Gerrit Photon <svc.photon-ci@broadcom.com> 6.12.123-5
- Fixes CVE-2026-98341
* Wed Dec 23 2026 Ankit Jain <ankit-aj.jain@broadcom.com> 6.12.123-4
- Fixes CVE-2026-98800
* Tue Dec 22 2026 Keerthana K <keerthana.kalyanasundaram@broadcom.com> 6.12.123-3
- Fixes CVE-2026-98747
* Tue Dec 22 2026 Ankit Jain <ankit-aj.jain@broadcom.com> 6.12.123-2
- Revert "drm/amdgpu,i915: make HWMON and ACPI_VIDEO optional".
* Sun Dec 20 2026 Gerrit Photon <svc.photon-ci@broadcom.com> 6.12.123-1
- Update to version 6.12.123
* Fri Dec 18 2026 Srinidhi Rao <srinidhi.rao@broadcom.com> 6.12.122-3
- Fixes CVE-2026-52953
* Fri Dec 18 2026 Ajay Kaher <ajay.kaher@broadcom.com> 6.12.122-2
- Fixes CVE-2026-139120
* Wed Dec 16 2026 Gerrit Photon <svc.photon-ci@broadcom.com> 6.12.122-1
- Update to version 6.12.122
* Wed Dec 16 2026 Brennan Lamoreaux <brennan.lamoreaux@broadcom.com> 6.12.121-6
- Fixes CVE-2026-98814
* Tue Dec 15 2026 Ankit Jain <ankit-aj.jain@broadcom.com> 6.12.121-5
- drm/amdgpu,i915: make HWMON and ACPI_VIDEO optional
- Disable CONFIG_HWMON/CONFIG_ACPI_VIDEO so amdgpu loads when those
  modules are missing
* Tue Dec 15 2026 Shivani Agarwal <shivani.agarwal@broadcom.com> 6.12.121-4
- Fixes CVE-2026-98589
* Fri Dec 11 2026 Brennan Lamoreaux <brennan.lamoreaux@broadcom.com> 6.12.121-3
- sched/debug: Fix avg_vruntime() usage
* Thu Dec 10 2026 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 6.12.121-2
- Fix aarch64 build
* Wed Dec 09 2026 Brennan Lamoreaux <brennan.lamoreaux@broadcom.com> 6.12.121-1
- Update to version 6.12.121
* Wed Dec 09 2026 Brennan Lamoreaux <brennan.lamoreaux@broadcom.com> 6.12.119-4
- Fixes CVE-2026-80542, CVE-2026-89632, CVE-2026-98284, CVE-2026-98330, CVE-2026-98376
* Mon Dec 07 2026 Srinidhi Rao <srinidhi.rao@broadcom.com> 6.12.119-3
- Fixes CVE-2026-63941
* Mon Nov 30 2026 Shivani Agarwal <shivani.agarwal@broadcom.com> 6.12.119-2
- Fixes CVE-2026-72283, CVE-2026-90317, CVE-2026-90401
* Mon Nov 23 2026 Gerrit Photon <svc.photon-ci@broadcom.com> 6.12.119-1
- Update to version 6.12.119
* Fri Nov 20 2026 Keerthana K <keerthana.kalyanasundaram@broadcom.com> 6.12.116-4
- Fixes CVE-2026-92500
* Tue Nov 17 2026 Brennan Lamoreaux <brennan.lamoreaux@broadcom.com> 6.12.116-3
- Widen aead_request internal_iv to u64 and use atomic magic value
- FIPS canister plugins: don't compare offsets of pad field
* Tue Nov 17 2026 Ajay Kaher <ajay.kaher@broadcom.com> 6.12.116-2
- Fixes CVE-2026-99122
* Mon Nov 09 2026 Gerrit Photon <svc.photon-ci@broadcom.com> 6.12.116-1
- Update to version 6.12.116
* Mon Nov 09 2026 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 6.12.115-3
- Build for sr-91 and above
* Mon Nov 09 2026 Ajay Kaher <ajay.kaher@broadcom.com> 6.12.115-2
- Fixes CVE-2026-98570, CVE-2026-98810
* Tue Nov 03 2026 Gerrit Photon <svc.photon-ci@broadcom.com> 6.12.115-1
- Update to version 6.12.115
* Tue Nov 03 2026 Vamsi Krishna Brahmajosyula <vamsi-krishna.brahmajosyula@broadcom.com> 6.12.114-2
- extend release to 91
* Wed Oct 28 2026 Brennan Lamoreaux <brennan.lamoreaux@broadcom.com> 6.12.114-1
- Update to version 6.12.114
* Wed Oct 28 2026 Brennan Lamoreaux <brennan.lamoreaux@broadcom.com> 6.12.113-6
- Fixes CVE-2026-80631, CVE-2026-80668, CVE-2026-80705
* Fri Oct 23 2026 Guruswamy Basavaiah <guruswamy.basavaiah@broadcom.com> 6.12.113-5
- Fixes CVE-2026-80738, CVE-2026-89654
* Fri Oct 23 2026 Brennan Lamoreaux <brennan.lamoreaux@broadcom.com> 6.12.113-4
- Fixes CVE-2026-72355, CVE-2026-80670, CVE-2026-89637
* Thu Oct 22 2026 Shivani Agarwal <shivani.agarwal@broadcom.com> 6.12.113-3
- Fixes CVE-2026-72345, CVE-2026-89682, CVE-2026-90149, CVE-2026-90217, CVE-2026-90231, CVE-2026-90240, CVE-2026-90343, CVE-2026-92499, CVE-2026-93221
* Wed Oct 21 2026 Alex James <alex.james@broadcom.com> 6.12.113-2
- Support Intel TDX guests without UEFI
* Mon Oct 19 2026 Gerrit Photon <svc.photon-ci@broadcom.com> 6.12.113-1
- Update to version 6.12.113
* Mon Oct 19 2026 Brennan Lamoreaux <brennan.lamoreaux@broadcom.com> 6.12.112-7
- Fixes CVE-2026-63858
* Tue Oct 13 2026 Brennan Lamoreaux <brennan.lamoreaux@broadcom.com> 6.12.112-6
- Bring back the unrolled loop for small user copies on CPUs without FSRM
* Tue Oct 13 2026 Guruswamy Basavaiah <guruswamy.basavaiah@broadcom.com> 6.12.112-5
- Fixes CVE-2026-80634
* Tue Oct 13 2026 Shivani Agarwal <shivani.agarwal@broadcom.com> 6.12.112-4
- Fixes CVE-2026-74723, CVE-2026-89537
* Tue Oct 13 2026 Shivani Agarwal <shivani.agarwal@broadcom.com> 6.12.112-3
- Fixes CVE-2026-90104
* Mon Oct 12 2026 Keerthana K <keerthana.kalyanasundaram@broadcom.com> 6.12.112-2
- Fixes CVE-2026-74752
* Tue Oct 06 2026 Vamsi Krishna Brahmajosyula <vamsi-krishna.brahmajosyula@broadcom.com> 6.12.112-1
- Update to version 6.12.112
* Wed Sep 30 2026 Srinidhi Rao <srinidhi.rao@broadcom.com> 6.12.111-3
- Fix jent mem free.
* Mon Sep 28 2026 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 6.12.111-2
- Fix aarch64 build: set RELR configs for sr92+ (binutils >= 2.46.1)
* Wed Sep 23 2026 Ajay Kaher <ajay.kaher@broadcom.com> 6.12.111-1
- Update to version 6.12.111
* Wed Sep 23 2026 Keerthana K <keerthana.kalyanasundaram@broadcom.com> 6.12.109-10
- Fixes CVE-2026-46325, CVE-2026-68242, CVE-2026-68258
* Mon Sep 21 2026 Keerthana K <keerthana.kalyanasundaram@broadcom.com> 6.12.109-9
- Revert D-TLS ZERO COPY driver
* Mon Sep 21 2026 Brennan Lamoreaux <brennan.lamoreaux@broadcom.com> 6.12.109-8
- Fixes CVE-2026-68426
* Mon Sep 21 2026 Shivani Agarwal <shivani.agarwal@broadcom.com> 6.12.109-7
- Fixes CVE-2026-64388, CVE-2026-72031, CVE-2026-72341, CVE-2026-72439
* Fri Sep 18 2026 Guruswamy Basavaiah <guruswamy.basavaiah@broadcom.com> 6.12.109-6
- Fixes CVE-2026-68337, CVE-2026-68441
* Thu Sep 17 2026 srinidhira0 <srinidhi.rao@broadcom.com> 6.12.109-5
- Fixes CVE-2026-43464, CVE-2026-45932, CVE-2026-46324, CVE-2026-52956
* Wed Sep 16 2026 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 6.12.109-4
- Use rpm macros while building
- Fix rpm build warnings
* Wed Sep 16 2026 Keerthana K <keerthana.kalyanasundaram@broadcom.com> 6.12.109-3
- Fixes CVE-2026-80785
* Tue Sep 15 2026 Guruswamy Basavaiah <guruswamy.basavaiah@broadcom.com> 6.12.109-2
- Fixes CVE-2026-74605, CVE-2026-74611
* Fri Sep 11 2026 Ajay Kaher <ajay.kaher@broadcom.com> 6.12.109-1
- Update to version 6.12.109
* Fri Sep 11 2026 Ajay Kaher <ajay.kaher@broadcom.com> 6.12.107-11
- Fixes CVE-2026-68399, CVE-2026-68404, CVE-2026-68409, CVE-2026-68441, CVE-2026-68447, CVE-2026-74571
* Thu Sep 10 2026 Vamsi Krishna Brahmajosyula <vamsi-krishna.brahmajosyula@broadcom.com> 6.12.107-10
- version bump to build along with sysdig and falco
* Thu Sep 10 2026 Shivani Agarwal <shivani.agarwal@broadcom.com> 6.12.107-9
- Fixes CVE-2026-74571, CVE-2026-80580
* Tue Sep 08 2026 Brennan Lamoreaux <brennan.lamoreaux@broadcom.com> 6.12.107-8
- Fixes CVE-2026-63853, CVE-2026-63879, CVE-2026-64036, CVE-2026-64058, CVE-2026-64078
* Tue Sep 08 2026 srinidhira0 <srinidhi.rao@broadcom.com> 6.12.107-7
- Fixes CVE-2026-64160
* Tue Sep 08 2026 Ankit Jain <ankit-aj.jain@broadcom.com> 6.12.107-6
- Fixes CVE-2026-72366, CVE-2026-72463, CVE-2026-72493, CVE-2026-74268, CVE-2026-74269
* Tue Sep 08 2026 Shivani Agarwal <shivani.agarwal@broadcom.com> 6.12.107-5
- Fixes CVE-2026-72413, CVE-2026-72423
* Mon Sep 07 2026 Brennan Lamoreaux <brennan.lamoreaux@broadcom.com> 6.12.107-4
- Fixes CVE-2026-72288, CVE-2026-72355
* Wed Sep 02 2026 Brennan Lamoreaux <brennan.lamoreaux@broadcom.com> 6.12.107-3
- sched_info_enqueue: don't update last_queued on delayed migration
* Tue Sep 01 2026 Bo Gan <bo.gan@broadcom.com> 6.12.107-2
- Backport upstream fix to solve ACPI PNP0C01/PNP0C02 device registration with platform driver
* Mon Aug 31 2026 Ajay Kaher <ajay.kaher@broadcom.com> 6.12.107-1
- Update to version 6.12.107
* Mon Aug 31 2026 Keerthana K <keerthana.kalyanasundaram@broadcom.com> 6.12.103-11
- Fix CVE-2026-68082
* Wed Aug 26 2026 Alexey Makhalov <alexey.makhalov@broadcom.com> 6.12.103-10
- Fix CRX memory overhead regression
* Tue Aug 25 2026 Ajay Kaher <ajay.kaher@broadcom.com> 6.12.103-9
- Fixes CVEs
* Tue Aug 25 2026 Guruswamy Basavaiah <guruswamy.basavaiah@broadcom.com> 6.12.103-8
- Fixes CVE-2026-63979, CVE-2026-64024, CVE-2026-64066, CVE-2026-64067, CVE-2026-64068
* Fri Aug 21 2026 Garrett Goble <Garrett.Goble@broadcom.com> 6.12.103-7
- Update SBX driver
* Fri Aug 21 2026 Srinidhi Rao <srinidhi.rao@broadcom.com> 6.12.103-6
- Make ima module to use lib sha1 instead of crypto shash
* Wed Aug 19 2026 Vamsi Krishna Brahmajosyula <vamsi-krishna.brahmajosyula@broadcom.com> 6.12.103-5
- Remove selinux=0 from default cmdline; SELinux is now disabled via selinux-policy
* Mon Aug 17 2026 Keerthana K <keerthana.kalyanasundaram@broadcom.com> 6.12.103-4
- Update canister v6.12.60-18.2 with rap_plugin function alignment gap fix
* Sat Aug 15 2026 Vamsi Krishna Brahmajosyula <vamsi-krishna.brahmajosyula@broadcom.com> 6.12.103-3
- Extend to build for 91 and above
* Thu Aug 13 2026 srinidhira0 <srinidhi.rao@broadcom.com> 6.12.103-2
- Fixes CVE-2026-52988, CVE-2026-52991, CVE-2026-53089, CVE-2026-53091
* Mon Aug 10 2026 Gerrit Photon <svc.photon-ci@broadcom.com> 6.12.103-1
- Update to version 6.12.103
* Thu Aug 06 2026 Vamsi Krishna Brahmajosyula <vamsi-krishna.brahmajosyula@broadcom.com> 6.12.96-8
- Make SELinux opt-in by default (add selinux=0 to default cmdline)
* Wed Aug 05 2026 Gerrit Photon <svc.photon-ci@broadcom.com> 6.12.96-7
- Fixes CVE-2025-40158, CVE-2025-68745, CVE-2026-63872, CVE-2026-64076, CVE-2026-64077
* Mon Aug 03 2026 Shivani Agarwal <shivani.agarwal@broadcom.com> 6.12.96-6
- Fixes CVE-2025-40074, CVE-2025-68353, CVE-2026-23208, CVE-2026-43009, CVE-2026-43485
* Thu Jul 30 2026 Keerthana K <keerthana.kalyanasundaram@broadcom.com> 6.12.96-5
- Update canister v6.12.60-18.1 with CVE-2026-64313 fix
* Thu Jul 30 2026 Keerthana K <keerthana.kalyanasundaram@broadcom.com> 6.12.96-4
- Fixes CVE-2026-43197, CVE-2026-43198
* Tue Jul 28 2026 Ankit Jain <ankit-aj.jain@broadcom.com> 6.12.96-3
- Backport upstream randomize_kstack: Unify random source across arches
- (a96ef5848cb0).
* Mon Jul 27 2026 Ajay Kaher <ajay.kaher@broadcom.com> 6.12.96-2
- Fixes CVE-2026-31589, CVE-2026-43414, CVE-2026-43465, CVE-2026-53224, CVE-2026-53246, CVE-2026-53260
* Mon Jul 20 2026 Gerrit Photon <svc.photon-ci@broadcom.com> 6.12.96-1
- Update to version 6.12.96
* Tue Jul 07 2026 Bo Gan <bo.gan@broadcom.com> 6.12.95-2
- Fix for vmxnet3 BUG_ON in vmxnet3_get_hdr_len()
* Mon Jul 06 2026 Gerrit Photon <svc.photon-ci@broadcom.com> 6.12.95-1
- Update to version 6.12.95
* Tue Jun 30 2026 Mounesh Badiger<mounesh.badiger@broadcom.com> 6.12.94-2
-viomem: Add IOCTL to re-size the viomem memory
* Mon Jun 22 2026 Gerrit Photon <svc.photon-ci@broadcom.com> 6.12.94-1
- Update to version 6.12.94
* Sat Jun 20 2026 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 6.12.92-4
- Add mpc-devel to build requires
* Thu Jun 11 2026 Alexey Makhalov <alexey.makhalov@broadcom.com> 6.12.92-3
- NEWCA initrd: fix hardlink sealing
* Thu Jun 04 2026 Ankit Jain <ankit-aj.jain@broadcom.com> 6.12.92-2
- Consolidate CVE patches into kernel_cve_patches.inc (range 3000-3999)
* Tue Jun 02 2026 Shivani Agarwal <shivani.agarwal@broadcom.com> 6.12.92-1
- Update to version 6.12.92
- Fix CVE-2025-68359 and CVE-2026-43101
- sshedi: fix vmlinux exclusion issue from debuginfo rpm
* Wed May 27 2026 Brennan Lamoreaux <brennan.lamoreaux@broadcom.com> 6.12.87-5
- Fix CVE-2026-43083
* Fri May 22 2026 Guruswamy Basavaiah <guruswamy.basavaiah@broadcom.com> 6.12.87-4
- Removed xerces-c-devel from BuildRequires
* Thu May 14 2026 Rishi Chhibber <rishi.chhibber@broadcom.com> 6.12.87-3
- Add D-TLS Zero Copy Driver
* Wed May 13 2026 Srinidhi Rao <srinidhi.rao@broadcom.com> 6.12.87-2
- Remove libdnet BuildReuires dependency
* Mon May 11 2026 Brennan Lamoreaux <brennan.lamoreaux@broadcom.com> 6.12.87-1
- Update to version 6.12.87
* Wed May 06 2026 Satish Ramachandran <satish.ramachandran@broadcom.com> 6.12.78-5
- Update SBX DTLS patch to provide workload VM UUID
* Tue May 05 2026 Ankit Jain <ankit-aj.jain@broadcom.com> 6.12.78-4
- Moved SPECS/linux/v6.12(common branch) to SPECS/linux(5.0 branch)
- Used merge commit to keep the history in 5.0 itself
* Mon Apr 13 2026 Ankit Jain <ankit-aj.jain@broadcom.com> 6.12.78-3
- Enable AMD AI compute module.
* Fri Apr 10 2026 Ajay Kaher <ajay.kaher@broadcom.com> 6.12.78-2
- Fixes for vmwptp driver
* Thu Mar 26 2026 Keerthana K <keerthana.kalyanasundaram@broadcom.com> 6.12.78-1
- Update to version 6.12.78
* Mon Mar 16 2026 Alexey Makhalov <alexey.makhalov@broadcom.com> 6.12.69-7
- SELinux as a default LSM
* Mon Mar 09 2026 Keerthana K <keerthana.kalyanasundaram@broadcom.com> 6.12.69-6
- Fix af_unix boolean registration from the wrong array to the correct one
* Mon Mar 09 2026 Albert Guo <albert.guo@broadcom.com> 6.12.69-5
- Ported 8 9P patches for VDFS from 6.1.y to 6.12.y.
* Mon Mar 02 2026 Shivani Agarwal <shivani.agarwal@broadcom.com> 6.12.69-4
- Fix aarch64 build
* Thu Feb 26 2026 Bo Gan <bo.gan@broadcom.com> 6.12.69-3
- Enable MEMCG_V1 and CPUSETS_V1 for other flavors as generic/x86 does
* Fri Feb 20 2026 Alexey Makhalov <alexey.makhalov@broadcom.com> 6.12.69-2
- Support steal clock on TDX enabled VMs
* Wed Feb 11 2026 Shivani Agarwal <shivani.agarwal@broadcom.com> 6.12.69-1
- Update to version 6.12.69
* Wed Feb 11 2026 Brennan Lamoreaux <brennan.lamoreaux@broadcom.com> 6.12.60-16
- Port ARM patches to v6.12 and include new patch to
- report guest crashes to the VMware hypervisor
* Fri Feb 06 2026 Keerthana K <keerthana.kalyanasundaram@broadcom.com> 6.12.60-15
- Update canister version to 6.12.60-18
* Fri Feb 06 2026 Ankit Jain <ankit-aj.jain@broadcom.com> 6.12.60-14
- Disabling FIPS build until canister finalised.
* Tue Feb 03 2026 Ankit Jain <ankit-aj.jain@broadcom.com> 6.12.60-13
- Add viomem kernel module
* Tue Feb 03 2026 Brennan Lamoreaux <brennan.lamoreaux@broadcom.com> 6.12.60-12
- Track internal/external requests to jitterentropy
* Mon Feb 02 2026 Srinidhi Rao <srinidhi.rao@broadcom.com> 6.12.60-11
- Enable CONFIG_TDX_GUEST_DRIVER required for CoCo.
* Tue Jan 27 2026 Vamsi Krishna Brahmajosyula <vamsi-krishna.brahmajosyula@broadcom.com> 6.12.60-10
- enable infiniband, mlx5 support
- match config-esx_x86_64 from 6.1 spec
* Thu Jan 22 2026 Keerthana K <keerthana.kalyanasundaram@broadcom.com> 6.12.60-9
- Update canister version to 6.12.60-13
- Add patch to address UAF (req->iv) in seqiv.c
* Wed Jan 14 2026 Satish Ramachandran <satish.ramachandran@broadcom.com> 6.12.60-8
- Add SBX DTLS kernel driver patch
* Tue Jan 06 2026 Guruswamy Basavaiah <guruswamy.basavaiah@broadcom.com> 6.12.60-7
- Enable CONFIG_MTD
* Fri Dec 19 2025 Guruswamy Basavaiah <guruswamy.basavaiah@broadcom.com> 6.12.60-6
- Disable unique naming for *.ko.debug to make crash utility happy
* Fri Dec 12 2025 Kuntal Nayak <kuntal.nayak@broadcom.com> 6.12.60-5
- Inject photon KM certificate to trusted keyring
* Mon Dec 08 2025 Ankit Jain <ankit-aj.jain@broadcom.com> 6.12.60-4
- Consuming canister.
* Fri Dec 05 2025 Guruswamy Basavaiah <guruswamy.basavaiah@broadcom.com> 6.12.60-3
- newca: avoid modifications of initrd pages.
* Thu Dec 04 2025 Guruswamy Basavaiah <guruswamy.basavaiah@broadcom.com> 6.12.60-2
- Enable CONFIG_ARM64_ERRATUM_3194386
* Thu Dec 04 2025 Srinidhi Rao <srinidhi.rao@broadcom.com> 6.12.60-1
- Update to version 6.12.60
* Fri Nov 14 2025 Brennan Lamoreaux <brennan.lamoreaux@broadcom.com> 6.12.57-2
- Add jitterentropy_rng_proxy
* Fri Nov 07 2025 Srinidhi Rao <srinidhi.rao@broadcom.com> 6.12.57-1
- Update to version 6.12.57
* Thu Nov 06 2025 Srinidhi Rao <srinidhi.rao@broadcom.com> 6.12.41-9
- Introduce new printk wrapper for FIPS canister.
* Fri Oct 10 2025 Alexey Makhalov <alexey.makhalov@broadcom.com> 6.12.41-8
- Consume a canister binary via RPM dependency
* Fri Oct 03 2025 Guruswamy Basavaiah <guruswamy.basavaiah@broadcom.com> 6.12.41-7
- Enable CONFIG_X86_SGX
* Mon Sep 29 2025 Srinidhi Rao <srinidhi.rao@broadcom.com> 6.12.41-6
- Cleanup jcw_kvzalloc_align
- Optimize jent init time during boot.
* Mon Sep 22 2025 Shivani Agarwal <shivani.agarwal@broadcom.com> 6.12.41-5
- crypto: zero initialize memory allocated via sock_kmalloc
* Thu Sep 11 2025 Ajay Kaher <ajay.kaher@broadcom.com> 6.12.41-4
- Fixes for vmwnet3 driver
* Thu Sep 11 2025 Srinidhi Rao <srinidhi.rao@broadcom.com> 6.12.41-3
- Select jitterentropy mem size as 32KB
- Disable jent_loop_shuffle in Jitterentropy.
* Thu Aug 21 2025 Alexey Makhalov <alexey.makhalov@broadcom.com> 6.12.41-2
- Build jitterentropy only fips=1 build.
- Prepare to apply newer canister binary.
* Thu Aug 14 2025 Srinidhi Rao <srinidhi.rao@broadcom.com> 6.12.41-1
- Update to version 6.12.41
* Fri Jul 18 2025 Srinidhi Rao <srinidhi.rao@broadcom.com> 6.12.34-3
- Add sample collection support for Jitterentropy.
* Mon Jun 30 2025 Brennan Lamoreaux <brennan.lamoreaux@broadcom.com> 6.12.34-2
- Mark certain structure fields as known differences between kernel and
- canister.
* Fri Jun 27 2025 Srinidhi Rao <srinidhi.rao@broadcom.com> 6.12.34-1
- Upgrade linux to version 6.12.34
* Fri Jun 13 2025 Brennan Lamoreaux <brennan.lamoreaux@broadcom.com> 6.12.1-5
- Introduce FIPS canister plugins
* Tue Jun 03 2025 Srinidhi Rao <srinidhi.rao@broadcom.com> 6.12.1-4
- Changes to Jitterentropy.
* Sun May 11 2025 Ankit Jain <ankit-aj.jain@broadcom.com> 6.12.1-3
- Disable alloc_hook_tags if MEM_PROFILING is disabled
* Sat May 10 2025 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 6.12.1-2
- Require coreutils and remove xml-security-c-devel from build requires
* Mon Dec 16 2024 Ajay Kaher <ajay.kaher@broadcom.com> 6.12.1-1
- Upgrade to version 6.12.x.
* Wed Oct 16 2024 Ajay Kaher <ajay.kaher@broadcom.com> 6.6.28-2
- Fix ptp_vmw for ptp_vmw_adjfine
* Thu Sep 05 2024 Srinidhi Rao <srinidhi.rao@broadcom.com> 6.6.28-1
- Upgrade to version 6.6.x.
* Mon Apr 29 2024 Kuntal Nayak <kuntal.nayak@broadcom.com> 6.1.83-2
- Patched CVE-2024-26643
* Mon Apr 29 2024 Keerthana K <keerthana.kalyanasundaram@broadcom.com> 6.1.83-1
- Update to version 6.1.83
- Fix CVE-2024-26642
* Mon Apr 29 2024 Kuntal Nayak <kuntal.nayak@broadcom.com> 6.1.81-6
- Update SBAT verification
* Mon Apr 29 2024 Srinidhi Rao <srinidhi.rao@broadcom.com> 6.1.81-5
- Defer the initialization of jitterentropy.
* Mon Apr 29 2024 Brennan Lamoreaux <brennan.lamoreaux@broadcom.com> 6.1.81-4
- Fix CVE-2024-52452
* Mon Apr 29 2024 Ajay Kaher <ajay.kaher@broadcom.com> 6.1.81-3
- Fix CVE-2023-52585
* Mon Apr 29 2024 Srish Srinivasan <srish.srinivasan@broadcom.com> 6.1.81-2
- Patched CVE-2024-26585
* Mon Apr 29 2024 Srish Srinivasan <srish.srinivasan@broadcom.com> 6.1.81-1
- Update to version 6.1.81, patched CVE-2024-26584
* Mon Apr 29 2024 Guruswamy Basavaiah <guruswamy.basavaiah@broadcom.com> 6.1.79-2
- Fixes CVE-2024-23307 and CVE-2024-22099
* Mon Apr 29 2024 Vamsi Krishna Brahmajosyula <vamsi-krishna.brahmajosyula@broadcom.com> 6.1.79-1
- Update to version 6.1.79
* Mon Apr 29 2024 Shivani Agarwal <shivani.agarwal@broadcom.com> 6.1.77-1
- Update to version 6.1.77
* Mon Apr 29 2024 Ajay Kaher <ajay.kaher@broadcom.com> 6.1.75-1
- Update to version 6.1.75
* Mon Apr 29 2024 Guruswamy Basavaiah <guruswamy.basavaiah@broadcom.com> 6.1.70-6
- Fix CVE-2023-6915
* Mon Apr 29 2024 Bryan Tan <bryan-bt.tan@broadcom.com> 6.1.70-5
- Fix refcount underflow in vsock
* Mon Apr 29 2024 Ajay Kaher <ajay.kaher@broadcom.com> 6.1.70-4
- Fix CVE-2024-0340
* Mon Apr 29 2024 Kuntal Nayak <nkuntal@vmware.com> 6.1.70-3
- Fix CVE-2023-39191
* Mon Apr 29 2024 Kuntal Nayak <nkuntal@vmware.com> 6.1.70-2
- Fix CVE-2023-5633
* Mon Apr 29 2024 Ashwin Dayanand Kamat <kashwindayan@vmware.com> 6.1.70-1
- Update to version 6.1.70
* Mon Apr 29 2024 Keerthana K <keerthanak@vmware.com> 6.1.62-12
- Increase CONFIG_LOG_BUF_SHIFT to 18
- Decrease CONFIG_LOG_CPU_MAX_BUF_SHIFT to 12
* Tue Mar 26 2024 Ashwin Dayanand Kamat <ashwin.kamat@broadcom.com> 6.1.62-11
- Fix proc_sched_rt01 ltp testcase failure
* Mon Feb 12 2024 Srish Srinivasan <srish.srinivasan@broadcom.com> 6.1.62-10
- Update canister version to 5.0.0-6.1.75-2
* Wed Dec 20 2023 Keerthana K <keerthanak@vmware.com> 6.1.62-9
- Update canister to 5.0.0-6.1.62-13
* Wed Dec 20 2023 Keerthana K <keerthanak@vmware.com> 6.1.62-8
- FIPS: Add log messages for approved and non-approved services
- Remove fips=2 logic
* Wed Dec 20 2023 Keerthana K <keerthanak@vmware.com> 6.1.62-7
- Added self-tests for rsa-pkcs1pad in combination with sha1, sha224, sha384 and sha512
* Wed Dec 20 2023 Keerthana K <keerthanak@vmware.com> 6.1.62-6
- Update canister to 5.0.0-6.1.62-7
* Wed Dec 20 2023 Keerthana K <keerthanak@vmware.com> 6.1.62-5
- Update canister to 5.0.0-6.1.62-2
* Wed Dec 20 2023 Vamsi Krishna Brahmajosyula <vbrahmajosyula@vmware.com> 6.1.62-4
- Fix RSA self tests
* Wed Nov 29 2023 Brennan Lamoreaux <blamoreaux@vmware.com> 6.1.62-3
- Fix for CVE-2023-2176
* Wed Nov 29 2023 Ajay Kaher <akaher@vmware.com> 6.1.62-2
- Enabling VFIO, UIO and IOMMU support
* Wed Nov 29 2023 Ankit Jain <ankitja@vmware.com> 6.1.62-1
- Update to version 6.1.62
* Wed Nov 29 2023 Albert Guo <aguo@vmware.com> 6.1.60-5
- Use iov_iter_revert() to fix offset of iov.
* Wed Nov 29 2023 Ankit Jain <ankitja@vmware.com> 6.1.60-4
- Fix for CVE-2023-0597
* Wed Nov 29 2023 Srish Srinivasan <ssrish@vmware.com> 6.1.60-3
- Remove kat_build and its associated spec changes
* Wed Nov 29 2023 Srinidhi Rao <srinidhir@vmware.com> 6.1.60-2
- Jitterentropy sample collection support in ACVP Build.
* Wed Nov 29 2023 Vamsi Krishna Brahmajosyula <vbrahmajosyula@vmware.com> 6.1.60-1
- Upgrade to 6.1.60
* Wed Nov 29 2023 Alexey Makhalov <amakhalov@vmware.com> 6.1.56-9
- Add .sbat section for bzImage
- newca: fixes and enhancements
* Wed Nov 29 2023 Srish Srinivasan <ssrish@vmware.com> 6.1.56-8
- Upgrade canister to 5.0.0-6.1.56-6
* Wed Nov 29 2023 Srish Srinivasan <ssrish@vmware.com> 6.1.56-7
- Added cts to crypto self-tests
- Removed rsa(pkcs1pad, sha256), rsa(pkcs1pad, sha512),
  cbc, and ctr from crypto self-tests
- Added ECC pubkey generation and verification success messages
* Wed Nov 29 2023 Albert Guo <aguo@vmware.com> 6.1.56-6
- Ported 11 9P patches (combined 2 of them) for VDFS from 4.19.y(photon3) to 6.1.y(photon5).
* Wed Nov 29 2023 Keerthana K <keerthanak@vmware.com> 6.1.56-5
- Modified ecdh-nist-p384 vector to generate ECC keypair
* Wed Nov 29 2023 Vamsi Krishna Brahmajosyula <vbrahmajosyula@vmware.com> 6.1.56-4
- Upgrade canister to 5.0.0-6.1.56-3
* Wed Nov 29 2023 Srish Srinivasan <ssrish@vmware.com> 6.1.56-3
- Add missing self-test vector for ecdh-nist-p384 with genkey
* Wed Nov 29 2023 Srinidhi Rao <srinidhir@vmware.com> 6.1.56-2
- Jitterentropy wrapper changes.
* Wed Nov 29 2023 Vamsi Krishna Brahmajosyula <vbrahmajosyula@vmware.com> 6.1.56-1
- Upgrade to 6.1.56
* Wed Nov 29 2023 Vamsi Krishna Brahmajosyula <vbrahmajosyula@vmware.com> 6.1.53-7
- Fix for CVE-2023-42754
* Wed Nov 29 2023 Keerthana K <keerthanak@vmware.com> 6.1.53-6
- Revert crypto_test (tcrypt) config to 'm'
* Wed Nov 29 2023 Keerthana K <keerthanak@vmware.com> 6.1.53-5
- Enable fips and update canister binary version 5.0.0-6.1.53-4
- Removed jent_lock struct from ignore list of check_fips_canister
* Wed Nov 29 2023 Keerthana K <keerthanak@vmware.com> 6.1.53-4
- Add pkcs1pad test vectors in crytpo_self_test module
* Thu Nov 23 2023 Keerthana K <keerthanak@vmware.com> 6.1.53-3
- Fix CVE-2023-42756
* Thu Nov 23 2023 Keerthana K <keerthanak@vmware.com> 6.1.53-2
- Fix for CVE-2023-42755
* Thu Nov 23 2023 Roye Eshed <eshedr@vmware.com> 6.1.53-1
- Update to version 6.1.53
* Thu Nov 23 2023 Ajay Kaher <akaher@vmware.com> 6.1.45-7
- Fix: net: roundup issue in kmalloc_reserve()
* Thu Nov 23 2023 Brennan Lamoreaux <blamoreaux@vmware.com> 6.1.45-6
- Move all prep to %prep section
* Thu Nov 23 2023 Srish Srinivasan <ssrish@vmware.com> 6.1.45-5
- LKCM 5.0 specific changes to crypto self-tests and tcrypt
* Thu Nov 23 2023 Keerthana K <keerthanak@vmware.com> 6.1.45-4
- Build with jitterentropy v3.4.1
* Thu Nov 23 2023 Keerthana K <keerthanak@vmware.com> 6.1.45-3
- Update fips_canister version 6.1.45-3
* Wed Nov 22 2023 Ankit Jain <ankitja@vmware.com> 6.1.45-2
- Fix for CVE-2023-28464
* Wed Nov 22 2023 Ajay Kaher <akaher@vmware.com> 6.1.45-1
- Update to version 6.1.45
* Wed Nov 22 2023 Ajay Kaher <akaher@vmware.com> 6.1.41-2
- Fix: unconditional preserve CR4.MCE
* Wed Nov 22 2023 Ashwin Dayanand Kamat <kashwindayan@vmware.com> 6.1.41-1
- Update to version 6.1.41
* Wed Nov 22 2023 Ashwin Dayanand Kamat <kashwindayan@vmware.com> 6.1.37-1
- Update to version 6.1.37
* Wed Nov 22 2023 Brennan Lamoreaux <blamoreaux@vmware.com> 6.1.32-1
- Update to version 6.1.32
* Wed Nov 22 2023 Guruswamy Basavaiah <bguruswamy@vmware.com> 6.1.28-5
- disable kconfig CONFIG_RAID6_PQ_BENCHMARK
* Sun Nov 19 2023 Shreenidhi Shedi <sshedi@vmware.com> 6.1.28-4
- Bump version as a part of openssl upgrade
* Tue Oct 03 2023 Kuntal Nayak <nkunal@vmware.com> 6.1.28-3
- Kconfig to lockdown kernel in UEFI Secure Boot
* Sat Sep 23 2023 Guruswamy Basavaiah <bguruswamy@vmware.com> 6.1.28-2
- Cherry pick performance over security option for RETBleed (pos=1)
- patch from Photon 4.0
* Wed Sep 20 2023 Ankit Jain <ankitja@vmware.com> 6.1.28-1
- Update to version 6.1.28
* Tue Sep 19 2023 Ankit Jain <ankitja@vmware.com> 6.1.10-13
- tarfs: fixes buffer overflow
* Mon Jul 17 2023 Keerthana K <keerthanak@vmware.com> 6.1.10-12
- Use canister version 5.0.0-6.1.37-2
* Tue Jul 11 2023 Shreenidhi Shedi <sshedi@vmware.com> 6.1.10-11
- Bump version as a part of elfutils upgrade
* Wed Jun 21 2023 Garrett Goble <gobleg@vmware.com> 6.1.10-10
- Adding SBX kernel driver
* Tue Apr 25 2023 Shreenidhi Shedi <sshedi@vmware.com> 6.1.10-9
- Remove dracut & initramfs from requires
* Fri Mar 31 2023 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 6.1.10-8
- Expose Photon kernel macros to simplify building out-of-tree drivers.
* Thu Mar 30 2023 Brennan Lamoreaux <blamoreaux@vmware.com> 6.1.10-7
- Update drivers
- iavf: 4.8.2
- ice: 1.11.14
- i40e: 2.22.18
* Sun Mar 26 2023 Vamsi Krishna Brahmajosyula <vbrahmajosyula@vmware.com> 6.1.10-6
- Use canister version 5.0.0-6.1.10-8
* Tue Mar 21 2023 Shreenidhi Shedi <sshedi@vmware.com> 6.1.10-5
- Fix initramfs trigger
* Thu Mar 16 2023 Keerthana K <keerthanak@vmware.com> 6.1.10-4
- Enable FIPS canister binary usage
* Thu Mar 02 2023 Shreenidhi Shedi <sshedi@vmware.com> 6.1.10-3
- Fix initrd generation logic
- Add dracut, initramfs to requires
* Fri Feb 24 2023 Ankit Jain <ankitja@vmware.com> 6.1.10-2
- Exclude iavf.conf
* Wed Feb 22 2023 Bo Gan <ganb@vmware.com> 6.1.10-1
- Update to 6.1.10
* Thu Feb 16 2023 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 6.0.7-8
- Update i40e driver to v2.19.3 to prevent kernel warnings
* Thu Feb 02 2023 Shreenidhi Shedi <sshedi@vmware.com> 6.0.7-7
- Fix requires
* Mon Jan 30 2023 Keerthana K <keerthanak@vmware.com> 6.0.7-6
- Enable CONFIG_E1000E & CONFIG_E1000 for arm64
* Fri Jan 27 2023 Shivani Agarwal <shivania2@vmware.com> 6.0.7-5
- Enable CONFIG_DRM_I915
* Wed Jan 18 2023 Ajay Kaher <akaher@vmware.com> 6.0.7-4
- Fix aarch64 rpm build issue
* Fri Jan 13 2023 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 6.0.7-3
- Fix IRQ affinities of i40e, iavf and ice drivers
* Mon Jan 09 2023 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 6.0.7-2
- Update Intel drivers i40e to v2.16.11, iavf to v4.5.3 and ice to v1.9.11
* Mon Jan 09 2023 Bo Gan <ganb@vmware.com> 6.0.7-1
- Update to 6.0.7
- common: Change from SLAB to SLUB
- common: Enable BPF/JIT
- aarch64: match configs with x86 for arch independent features.
- aarch64: disable unused platform/drivers for VM.
* Fri Jan 06 2023 Vamsi Krishna Brahmajosyula <vbrahmajosyula@vmware.com> 5.10.142-4
- Bump up due to change in elfutils
* Mon Nov 21 2022 Ashwin Dayanand Kamat <kashwindayan@vmware.com> 5.10.142-3
- Avoid extra scanning for peer host bridges when mmconfig is initialized.
* Thu Oct 20 2022 Vamsi Krishna Brahmajosyula <vbrahmajosyula@vmware.com> 5.10.142-2
- Fix build with latest toolchain
* Wed Sep 28 2022 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 5.10.142-1
- Update to version 5.10.142
* Tue Sep 27 2022 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 5.10.132-1
- Update to version 5.10.132
* Tue Sep 27 2022 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 5.10.118-11
- Backport fixes for CVE-2022-0500
* Tue Sep 27 2022 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 5.10.118-10
- Fix for CVE-2022-2585, CVE-2022-2586 and CVE-2022-2588
* Tue Sep 27 2022 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 5.10.118-9
- tarfs: fix error for empty tar archive
* Tue Sep 27 2022 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 5.10.118-8
- Fix multiple issues in tarfs
* Tue Sep 27 2022 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 5.10.118-7
- Update iavf driver to v4.4.2
- Update ice driver to v1.8.3
- .config: Enable CONFIG_NET_DEVLINK=y (ice v1.8.3 needs it)
* Mon Sep 26 2022 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 5.10.118-6
- .config: enable CROSS_MEMORY_ATTACH
- Add elfutils-libelf-devel required to build objtool
- vmxnet3: enable software timestamping
* Fri Sep 23 2022 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 5.10.118-5
- .config: disable kernel accounting for memory cgroups
- Enable cgroup v1 stats
- .config: enable PERCPU_STATS
* Fri Sep 23 2022 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 5.10.118-4
- Avoid TSC recalibration
* Fri Sep 23 2022 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 5.10.118-3
- Fix for CVE-2022-21505
* Fri Sep 23 2022 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 5.10.118-2
- VMCI patches & configs
* Fri Sep 23 2022 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 5.10.118-1
- Update to version 5.10.118
* Fri Sep 23 2022 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 5.10.109-4
- Fix for CVE-2022-1966, CVE-2022-1972
* Thu Sep 22 2022 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 5.10.109-3
- Fix for CVE-2022-21499
* Thu Sep 22 2022 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 5.10.109-2
- Fix for CVE-2022-29582
* Wed Sep 21 2022 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 5.10.109-1
- Update to version 5.10.109
* Wed Sep 21 2022 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 5.10.103-4
- .config: Increase kernel log buffer size to fix regression.
* Tue Sep 20 2022 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 5.10.103-3
- Fix for CVE-2022-1016
* Mon Sep 19 2022 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 5.10.103-2
- Fix SEV and Hypercall alternative inst. patches
* Thu Sep 15 2022 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 5.10.103-1
- Update to version 5.10.103
* Thu Sep 15 2022 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 5.10.93-7
- Reduce kernel .data section by configuring smaller kernel log buffer (16)
- Speedup algos registration in non-fips mode
* Wed Sep 14 2022 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 5.10.93-6
- vtarfs: fix multiple issues
- tarfs: support for hardlink, fix uid/gid/mode issues
* Wed Sep 14 2022 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 5.10.93-5
- Fix for CVE-2022-0435
* Wed Sep 14 2022 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 5.10.93-4
- Fix for CVE-2022-0492
* Wed Sep 14 2022 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 5.10.93-3
- Fix for CVE-2022-22942
* Wed Sep 14 2022 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 5.10.93-2
- Fix CVE-2022-0330
* Wed Sep 14 2022 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 5.10.93-1
- Update to version 5.10.93
* Wed Sep 14 2022 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 5.10.83-7
- Update ptp_vmw with provider mode support
* Wed Sep 14 2022 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 5.10.83-6
- Fix CVE-2021-4155 and CVE-2021-4204
* Wed Sep 14 2022 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 5.10.83-5
- crypto_self_test and broken kattest module enhancements
- FIPS: Add module signing for crypto modules
* Tue Sep 13 2022 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 5.10.83-4
- mm: fix percpu allocation for memoryless nodes
- pvscsi: fix disk detection issue
* Tue Sep 13 2022 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 5.10.83-3
- remove lvm in add-drivers list
- lvm drivers are built as part of dm-mod
* Tue Sep 13 2022 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 5.10.83-2
- tarfs: Fix binary execution issue
* Mon Sep 12 2022 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 5.10.83-1
- Update to version 5.10.83
* Mon Aug 08 2022 Shreenidhi Shedi <sshedi@vmware.com> 5.10.78-17
- Scriptlets fixes and improvements
* Fri Jul 29 2022 Tejaswini Jayaramaiah <jtejaswini@vmware.com> 5.10.78-16
- Enable CONFIG_CGROUP_BPF in config to run containers with cgroup v2
* Wed Jun 29 2022 Keerthana K <keerthanak@vmware.com> 5.10.78-15
- Reduce FIPS canister memory footprint by disabling CONFIG_KALLSYMS_ALL
- Add only fips_canister-kallsyms to vmlinux instead of all symbols
* Fri Jun 24 2022 Shreenidhi Shedi <sshedi@vmware.com> 5.10.78-14
- Fix debug_package macro usage while adding vmlinux to debuginfo rpm
* Tue May 31 2022 Ajay Kaher <akaher@vmware.com> 5.10.78-13
- initialize MMCONFIG, if already not initialized
* Mon Apr 18 2022 Alexey Makhalov <amakhalov@vmware.com> 5.10.78-12
- Add objtool to the -devel package.
- Reduce kernel .data section by configuring smaller kernel log buffer
- .config(x86_64): enable amdgpu driver as a module
* Tue Apr 05 2022 Shreenidhi Shedi <sshedi@vmware.com> 5.10.78-11
- Enable CONFIG_EXT2_FS_XATTR & related parameters
* Mon Feb 28 2022 Vamsi Krishna Brahmajosyula <vbrahmajosyula@vmware.com> 5.10.78-10
- Port non-acpi hotplug support patch to 5.10.x
* Tue Feb 01 2022 Alexey Makhalov <amakhalov@vmware.com> 5.10.78-9
- Reduce kernel .text size by ~40% by removing .entry.text alignment.
* Tue Jan 25 2022 Alexey Makhalov <amakhalov@vmware.com> 5.10.78-8
- .config: enable squashfs module, enable crypto user api rng.
* Wed Dec 01 2021 Ashwin Dayanand Kamat <kashwindayan@vmware.com> 5.10.78-7
- Disable md5 algorithm for sctp if fips is enabled.
* Tue Nov 30 2021 Ashwin Dayanand Kamat <kashwindayan@vmware.com> 5.10.78-6
- Correct the config file for linux-esx on arm machine
* Tue Nov 23 2021 Ashwin Dayanand Kamat <kashwindayan@vmware.com> 5.10.78-5
- tarfs: A new readonly filesystem to mount tar archive
* Fri Nov 19 2021 Keerthana K <keerthanak@vmware.com> 5.10.78-4
- Remove vmci and vmw_balloon patches
- Update Hypervisor detection patch with review comments addressed
* Thu Nov 11 2021 Satya Naga Vasamsetty <svasamsetty@vmware.com> 5.10.78-3
- compile with openssl 3.0.0
* Mon Nov 08 2021 Keerthana K <keerthanak@vmware.com> 5.10.78-2
- Add out-of-tree i40e, iavf and ice drivers.
* Mon Nov 08 2021 Vikash Bansal <bvikas@vmware.com> 5.10.78-1
- Update to version 5.10.78
* Thu Oct 28 2021 Sharan Turlapati <sturlapati@vmware.com> 5.10.75-1
- Update to version 5.10.75
* Thu Oct 21 2021 Keerthana K <keerthanak@vmware.com> 5.10.61-7
- Arm64 VMware Hypervisor features
- Arm64 support for vmw_pvscsi, vmw_vmci and vmw_balloon
- vmxnet3: build only for x86 and arm64
* Thu Oct 21 2021 Keerthana K <keerthanak@vmware.com> 5.10.61-6
- Add arm64 support
* Mon Oct 18 2021 Alexey Makhalov <amakhalov@vmware.com> 5.10.61-5
- initramfs: large files support for newca
* Wed Oct 06 2021 Ankit Jain <ankitja@vmware.com> 5.10.61-4
- vtarfs: Fix memory allocation for entry pages
* Fri Sep 17 2021 Ankit Jain <ankitja@vmware.com> 5.10.61-3
- vtarfs: Added support for LongFilename/LongLink
* Tue Sep 07 2021 Ankit Jain <ankitja@vmware.com> 5.10.61-2
- vtarfs: Fix crash in vtarfs_file_read_iter()
* Fri Aug 27 2021 Ankit Jain <ankitja@vmware.com> 5.10.61-1
- Update to version 5.10.61
* Wed Aug 25 2021 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 5.10.52-3
- Enable ptp_vmw module (CONFIG_PTP_1588_CLOCK_VMW) in the config.
* Mon Aug 09 2021 Him Kalyan Bordoloi <bordoloih@vmware.com> 5.10.52-2
- Port crx patches
* Thu Aug 05 2021 Him Kalyan Bordoloi <bordoloih@vmware.com> 5.10.52-1
- Update to version 5.10.52
* Wed Jul 28 2021 Ankit Jain <ankitja@vmware.com> 5.10.46-3
- vtarfs: Fixed multiple mount executable issue,
-         Fixed fault handler
* Thu Jul 15 2021 Him Kalyan Bordoloi <bordoloih@vmware.com> 5.10.46-2
- Fix for CVE-2021-33909
* Mon Jun 28 2021 Sharan Turlapati <sturlapati@vmware.com> 5.10.46-1
- Update to version 5.10.46
* Tue Jun 22 2021 Sharan Turlapati <sturlapati@vmware.com> 5.10.42-3
- Fix for CVE-2021-3609
* Thu Jun 10 2021 Keerthana K <keerthanak@vmware.com> 5.10.42-2
- Added script to check structure compatibility between fips_canister.o and vmlinux.
* Thu Jun 03 2021 Keerthana K <keerthanak@vmware.com> 5.10.42-1
- Update to version 5.10.42
- .config: Enable CONFIG_FANOTIFY_ACCESS_PERMISSIONS
* Mon May 17 2021 Ajay Kaher <akaher@vmware.com> 5.10.35-1
- Update to version 5.10.35
* Thu May 13 2021 Sharan Turlapati <sturlapati@vmware.com> 5.10.25-10
- Fix for CVE-2021-23133
* Wed May 12 2021 Ankit Jain <ankitja@vmware.com> 5.10.25-9
- .config: Enable Netfilter modules required for NFT support
- .config: Enable Bonding driver support, NET_TEAM, NET_VRF
* Tue May 11 2021 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 5.10.25-8
- Fix CVE-2020-26147, CVE-2020-24587, CVE-2020-24586, CVE-2020-24588,
- CVE-2020-26145, CVE-2020-26141
* Tue May 11 2021 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 5.10.25-7
- Fix CVE-2021-3489, CVE-2021-3490, CVE-2021-3491
* Tue May 04 2021 Sharan Turlapati <sturlapati@vmware.com> 5.10.25-6
- Remove buf_info from device accessible structures in vmxnet3
* Thu Apr 29 2021 Alexey Makhalov <amakhalov@vmware.com> 5.10.25-5
- Update canister binary.
- use jent by drbg and ecc.
- Enable hmac(sha224) self test and broket KAT test.
* Thu Apr 22 2021 Keerthana K <keerthanak@vmware.com> 5.10.25-4
- Remove hmac(sha224) from broken kat test.
* Thu Apr 15 2021 Sharan Turlapati <sturlapati@vmware.com> 5.10.25-3
- Fix for CVE-2021-23133
* Thu Apr 15 2021 Srinidhi Rao <srinidhir@vmware.com> 5.10.25-2
- Fix for CVE-2021-29154
* Mon Mar 22 2021 Him Kalyan Bordoloi <bordoloih@vmware.com> 5.10.25-1
- Update to version 5.10.25
* Sun Mar 21 2021 Alexey Makhalov <amakhalov@vmware.com> 5.10.21-3
- Do not execute some tests twice
- Support future disablement of des3
- Do verbose build
- Canister update.
* Mon Mar 15 2021 Srinidhi Rao <srinidhir@vmware.com> 5.10.21-2
- Use jitterentropy rng instead of urandom in rng module.
* Mon Mar 08 2021 Vikash Bansal <bvikas@vmware.com> 5.10.21-1
- Update to version 5.10.21
* Mon Mar 01 2021 Alexey Makhalov <amakhalov@vmware.com> 5.10.4-14
- Enable FIPS canister
* Fri Feb 19 2021 Ankit Jain <ankitja@vmware.com> 5.10.4-13
- Enable CONFIG_ISCSI_TCP support
* Fri Feb 19 2021 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 5.10.4-12
- Fix /boot/photon.cfg symlink when /boot is a separate partition.
* Fri Feb 19 2021 Ajay Kaher <akaher@vmware.com> 5.10.4-11
- Added SEV-ES improvement patches
* Thu Feb 18 2021 Keerthana K <keerthanak@vmware.com> 5.10.4-10
- Disable fips canister.
* Thu Feb 18 2021 Ajay Kaher <akaher@vmware.com> 5.10.4-9
- Enable CONFIG_WDAT_WDT
* Thu Feb 18 2021 Ajay Kaher <akaher@vmware.com> 5.10.4-8
- lower the loglevel for floppy driver
* Mon Feb 15 2021 Ankit Jain <ankitja@vmware.com> 5.10.4-7
- Enable CONFIG_NF_TABLES support
* Thu Feb 11 2021 Keerthana K <keerthanak@vmware.com> 5.10.4-6
- Added crypto_self_test and kattest module.
- These patches are applied when kat_build is enabled.
* Wed Feb 03 2021 Ankit Jain <ankitja@vmware.com> 5.10.4-5
- Replaced syscalls routines based on user space address
- Removed set_fs() calls
* Thu Jan 28 2021 Alexey Makhalov <amakhalov@vmware.com> 5.10.4-4
- Use secure FIPS canister.
* Mon Jan 25 2021 Ankit Jain <ankitja@vmware.com> 5.10.4-3
- Enabled CONFIG_WIREGUARD
* Mon Jan 25 2021 Alexey Makhalov <amakhalov@vmware.com> 5.10.4-2
- Build kernel with FIPS canister.
* Wed Jan 06 2021 Bo Gan <ganb@vmware.com> 5.10.4-1
- Update to 5.10.4
- Drop out-of-tree SEV-ES functional patches (already upstreamed).
* Thu Dec 03 2020 Alexey Makhalov <amakhalov@vmware.com> 5.9.0-8
- halt_on_panic kernel cmdline.
- Improve no ACPI poweroff patch to support direct boot.
- .config: enable CONFIG_POWER_RESET_PIIX4_POWEROFF.
* Wed Nov 18 2020 Vikash Bansal <bvikas@vmware.com> 5.9.0-7
- Mark BAR0 (at offset 0x10) for PCI device 15ad:07b0 (VMXNET3) as variable
* Thu Nov 12 2020 Ajay Kaher <akaher@vmware.com> 5.9.0-6
- .config: support for floppy disk and ch341 usb to serial
* Tue Nov 10 2020 Keerthana K <keerthanak@vmware.com> 5.9.0-5
- Fix CVE-2020-8694
* Fri Nov 06 2020 Keerthana K <keerthanak@vmware.com> 5.9.0-4
- Fix CVE-2020-25704
* Tue Nov 03 2020 Srinidhi Rao <srinidhir@vmware.com> 5.9.0-3
- Remove the support of fipsify and hmacgen
* Tue Oct 27 2020 Srinidhi Rao <srinidhir@vmware.com> 5.9.0-2
- Enable vtarfs support as module
* Mon Oct 19 2020 Bo Gan <ganb@vmware.com> 5.9.0-1
- Update to 5.9.0
* Thu Oct 08 2020 Ankit Jain <ankitja@vmware.com> 5.9.0-rc7.2
- Added vtar Support.
- Disabled by default, Enable CONFIG_VTAR as builtin only
* Wed Sep 30 2020 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 5.9.0-rc7.1
- Update to version 5.9.0-rc7
* Mon Sep 21 2020 Bo Gan <ganb@vmware.com> 5.9.0-rc4.1
- Update to 5.9.0-rc4
- AMD SEV-ES Support
* Tue Sep 8 2020 Him Kalyan Bordoloi <bordoloih@vmware.com> 4.19.127-4
- Enable sysrq magic in config
* Mon Jul 27 2020 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 4.19.127-3
- Fix CVE-2020-14331
* Tue Jun 23 2020 Tapas Kundu <tkundu@vmware.com> 4.19.127-2
- Mass Removal Python2
* Tue Jun 23 2020 Keerthana K <keerthanak@vmware.com> 4.19.127-1
- Update to version 4.19.127
* Fri Jun 05 2020 Ankit Jain <ankitja@vmware.com> 4.19.115-5
- Enabled CONFIG_BINFMT_MISC
* Wed Jun 03 2020 Alexey Makhalov <amakhalov@vmware.com> 4.19.115-4
- fs/9p: local lock support
* Tue Jun 02 2020 Vikash Bansal <bvikas@vmware.com> 4.19.115-3
- Add patch to fix CVE-2019-18885
* Mon Jun 01 2020 Shreenidhi Shedi <sshedi@vmware.com> 4.19.115-2
- Keep modules of running kernel till next boot
* Fri May 29 2020 Alexey Makhalov <amakhalov@vmware.com> 4.19.115-1
- initramfs: zero-copy support
* Wed May 06 2020 Siddharth Chandrasekaran <csiddharth@vmware.com> 4.19.112-9
- Add patch to fix CVE-2020-10711
* Wed May 06 2020 Vikash Bansal <bvikas@vmware.com> 4.19.112-8
- Hardcoded the value of BARs in PCI_Probe for 2 more pci devices
* Wed Apr 29 2020 Keerthana K <keerthanak@vmware.com> 4.19.112-7
- Photon-checksum-generator version update to 1.1.
* Fri Apr 24 2020 Vikash Bansal <bvikas@vmware.com> 4.19.112-6
- Modified PCI Probe patch to store hardcoded values in lookup table
* Thu Apr 23 2020 Keerthana K <keerthanak@vmware.com> 4.19.112-5
- Fix __modules_install_post to skip compression for certain modules.
* Wed Apr 22 2020 Vikash Bansal <bvikas@vmware.com> 4.19.112-4
- Corrected number of bars for "LSI Logic" and typepo in is_known_device call
* Wed Apr 15 2020 Vikash Bansal <bvikas@vmware.com> 4.19.112-3
- HMAC-SHA256 digest of hmac_generator module moved to hmacgen package
* Tue Apr 14 2020 Alexey Makhalov <amakhalov@vmware.com> 4.19.112-2
- Refactor PCI probe patch (03-pci-probe.patch)
* Wed Apr 08 2020 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 4.19.112-1
- Update to version 4.19.112
* Wed Apr 08 2020 Alexey Makhalov <amakhalov@vmware.com> 4.19.104-3
- Improve hardcodded poweroff (03-poweroff.patch)
* Tue Mar 31 2020 Vikash Bansal <bvikas@vmware.com> 4.19.104-2
- hmac generation of crypto modules and initrd generation changes if fips=1
* Wed Mar 25 2020 Vikash Bansal <bvikas@vmware.com> 4.19.104-1
- Update to version 4.19.104
* Mon Mar 16 2020 Keerthana K <keerthanak@vmware.com> 4.19.97-8
- Adding Enhances depedency to hmacgen.
* Fri Mar 06 2020 Alexey Makhalov <amakhalov@vmware.com> 4.19.97-7
- 9p: file attributes caching support (cache=stat)
* Wed Mar 04 2020 Vikash Bansal <bvikas@vmware.com> 4.19.97-6
- Backporting of patch continuous testing of RNG from urandom
* Fri Feb 28 2020 Keerthana K <keerthanak@vmware.com> 4.19.97-5
- Enable CONFIG_CRYPT_TEST for FIPS.
* Tue Feb 25 2020 Ajay Kaher <akaher@vmware.com> 4.19.97-4
- Fix CVE-2019-16234
* Tue Feb 11 2020 Keerthana K <keerthanak@vmware.com> 4.19.97-3
- Add photon-checksum-generator source tarball and remove hmacgen patch.
- Exclude hmacgen.ko from base package.
* Wed Jan 29 2020 Keerthana K <keerthanak@vmware.com> 4.19.97-2
- Update tcrypt to test drbg_pr_sha256 and drbg_nopr_sha256.
- Update testmgr to add drbg_pr_ctr_aes256 test vectors.
* Fri Jan 17 2020 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 4.19.97-1
- Update to version 4.19.97
* Thu Jan 16 2020 Srinidhi Rao <srinidhir@vmware.com> 4.19.87-5
- Enable DRBG HASH and DRBG CTR support.
* Mon Jan 06 2020 Him Kalyan Bordoloi <bordoloih@vmware.com> 4.19.87-4
- Enable CONFIG_NF_CONNTRACK_ZONES
* Thu Jan 02 2020 Keerthana K <keerthanak@vmware.com> 4.19.87-3
- Modify tcrypt to remove tests for algorithms that are not supported in photon.
- Added tests for DH, DRBG algorithms.
* Fri Dec 20 2019 Keerthana K <keerthanak@vmware.com> 4.19.87-2
- Update fips Kat tests.
* Fri Dec 06 2019 Ajay Kaher <akaher@vmware.com> 4.19.87-1
- Update to version 4.19.87
* Tue Dec 03 2019 Keerthana K <keerthanak@vmware.com> 4.19.84-3
- Adding hmac sha256/sha512 generator kernel module for fips.
* Tue Nov 26 2019 Ajay Kaher <akaher@vmware.com> 4.19.84-2
- Fix CVE-2019-19062, CVE-2019-19066, CVE-2019-19072,
- CVE-2019-19073, CVE-2019-19074, CVE-2019-19078
* Tue Nov 12 2019 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 4.19.84-1
- Update to version 4.19.84
- Fix CVE-2019-18814
* Fri Nov 08 2019 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 4.19.82-1
- Update to version 4.19.82
* Thu Nov 07 2019 Jorgen Hansen (VMware) <jhansen@vmware.com> 4.19.79-2
- Fix vsock QP detach with outgoing data
* Tue Oct 15 2019 Ajay Kaher <akaher@vmware.com> 4.19.79-1
- Update to version 4.19.79
- Fix CVE-2019-17133
* Mon Oct 14 2019 Bo Gan <ganb@vmware.com> 4.19.76-4
- Recreate /dev/root in init
* Mon Oct 14 2019 Bo Gan <ganb@vmware.com> 4.19.76-3
- Enable IMA with SHA256 as default hash algorithm
* Thu Oct 10 2019 Harinadh D <hdommaraju@vmware.com> 4.19.76-2
- Adding lvm and dm-mod modules to support root as lvm
* Wed Oct 02 2019 Ajay Kaher <akaher@vmware.com> 4.19.76-1
- Update to version 4.19.76
* Mon Sep 30 2019 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 4.19.72-1
- Update to version 4.19.72
* Thu Sep 05 2019 Alexey Makhalov <amakhalov@vmware.com> 4.19.69-2
- Avoid oldconfig which leads to potential build hang
* Fri Aug 30 2019 Alexey Makhalov <amakhalov@vmware.com> 4.19.69-1
- Update to version 4.19.69
* Fri Aug 23 2019 Him Kalyan Bordoloi <bordoloih@vmware.com> 4.19.65-3
- .config: Enable CONFIG_IP_VS_WRR, CONFIG_IP_VS_SH, CONFIG_FB_EFI, CONFIG_TCG_TIS_CORE
* Tue Aug 13 2019 Daniel Müller <danielmuller@vmware.com> 4.19.65-2
- Add patch "Remove OOM_SCORE_ADJ_MAX limit check"
* Tue Aug 06 2019 Alexey Makhalov <amakhalov@vmware.com> 4.19.65-1
- Update to version 4.19.65
- Fix CVE-2019-1125 (SWAPGS)
* Tue Jul 30 2019 Keerthana K <keerthanak@vmware.com> 4.19.52-4
- Fix postun script.
* Tue Jul 02 2019 Alexey Makhalov <amakhalov@vmware.com> 4.19.52-3
- Fix 9p vsock 16bit port issue.
* Fri Jun 21 2019 Srinidhi Rao <srinidhir@vmware.com> 4.19.52-2
- Use LZ4 compression and enable VMXNET3 as built-in for linux-esx
* Mon Jun 17 2019 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 4.19.52-1
- Update to version 4.19.52
- Fix CVE-2019-12456, CVE-2019-12379, CVE-2019-12380, CVE-2019-12381,
- CVE-2019-12382, CVE-2019-12378, CVE-2019-12455
* Tue May 14 2019 Keerthana K <keerthanak@vmware.com> 4.19.40-2
- Fix to parse through /boot folder and update symlink (/boot/photon.cfg) if
- mulitple kernels are installed and current linux kernel is removed.
* Tue May 07 2019 Ajay Kaher <akaher@vmware.com> 4.19.40-1
- Update to version 4.19.40
* Fri May 03 2019 Ajay Kaher <akaher@vmware.com> 4.19.32-3
- Enable SELinux kernel config
* Fri Mar 29 2019 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 4.19.32-2
- Fix CVE-2019-10125
* Wed Mar 27 2019 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 4.19.32-1
- Update to version 4.19.32
* Thu Mar 14 2019 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 4.19.29-1
- Update to version 4.19.29
* Tue Mar 05 2019 Ajay Kaher <akaher@vmware.com> 4.19.26-1
- Update to version 4.19.26
* Thu Feb 21 2019 Him Kalyan Bordoloi <bordoloih@vmware.com> 4.19.15-2
- Fix CVE-2019-8912
* Tue Jan 15 2019 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 4.19.15-1
- Update to version 4.19.15
- .config: Enable USB_SERIAL and USB_ACM
* Tue Jan 08 2019 Alexey Makhalov <amakhalov@vmware.com> 4.19.6-4
- Additional security hardening options in the config.
* Tue Jan 08 2019 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 4.19.6-3
- Fix crash on cpu hot-add.
* Fri Jan 04 2019 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 4.19.6-2
- Add out-of-tree patches from AppArmor and enable it by default.
* Mon Dec 10 2018 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 4.19.6-1
- Update to version 4.19.6
* Thu Nov 29 2018 Alexey Makhalov <amakhalov@vmware.com> 4.19.1-3
- Fix BAR4 is zero issue for IDE devices
* Thu Nov 15 2018 Ajay Kaher <akaher@vmware.com> 4.19.1-2
- Adding BuildArch
* Thu Nov 08 2018 Him Kalyan Bordoloi <bordoloih@vmware.com> 4.19.1-1
- Update to version 4.19.1
* Mon Sep 24 2018 Srivatsa S. Bhat <srivatsa@csail.mit.edu> 4.18.9-1
- Update to version 4.18.9
* Wed Sep 19 2018 Srivatsa S. Bhat <srivatsa@csail.mit.edu> 4.14.67-1
- Update to version 4.14.67
* Tue Sep 18 2018 Srivatsa S. Bhat <srivatsa@csail.mit.edu> 4.14.54-3
- Add rdrand-based RNG driver to enhance kernel entropy.
* Sun Sep 02 2018 Srivatsa S. Bhat <srivatsa@csail.mit.edu> 4.14.54-2
- Add full retpoline support by building with retpoline-enabled gcc.
* Mon Jul 09 2018 Him Kalyan Bordoloi <bordoloih@vmware.com> 4.14.54-1
- Update to version 4.14.54
* Fri Feb 02 2018 Alexey Makhalov <amakhalov@vmware.com> 4.14.8-1
- Version update
* Tue Dec 19 2017 Srivatsa S. Bhat <srivatsa@csail.mit.edu> 4.9.66-2
- Enable audit support (CONFIG_AUDIT=y)
* Mon Dec 04 2017 Srivatsa S. Bhat <srivatsa@csail.mit.edu> 4.9.66-1
- Version update
* Tue Nov 21 2017 Srivatsa S. Bhat <srivatsa@csail.mit.edu> 4.9.64-1
- Version update
* Mon Nov 06 2017 Srivatsa S. Bhat <srivatsa@csail.mit.edu> 4.9.60-1
- Version update
* Wed Oct 25 2017 Anish Swaminathan <anishs@vmware.com> 4.9.53-5
- Enable x86 vsyscall emulation
* Tue Oct 17 2017 Alexey Makhalov <amakhalov@vmware.com> 4.9.53-4
- Enable vsyscall emulation
- Do not use deprecated -q depmod option
* Wed Oct 11 2017 Srivatsa S. Bhat <srivatsa@csail.mit.edu> 4.9.53-3
- Add patch "KVM: Don't accept obviously wrong gsi values via
    KVM_IRQFD" to fix CVE-2017-1000252.
* Tue Oct 10 2017 Alexey Makhalov <amakhalov@vmware.com> 4.9.53-2
- Build hang (at make oldconfig) fix.
* Thu Oct 05 2017 Srivatsa S. Bhat <srivatsa@csail.mit.edu> 4.9.53-1
- Version update
* Mon Oct 02 2017 Srivatsa S. Bhat <srivatsa@csail.mit.edu> 4.9.52-3
- Allow privileged CLONE_NEWUSER from nested user namespaces.
* Mon Oct 02 2017 Srivatsa S. Bhat <srivatsa@csail.mit.edu> 4.9.52-2
- Fix CVE-2017-11472 (ACPICA: Namespace: fix operand cache leak)
* Mon Oct 02 2017 Srivatsa S. Bhat <srivatsa@csail.mit.edu> 4.9.52-1
- Version update
* Mon Sep 18 2017 Alexey Makhalov <amakhalov@vmware.com> 4.9.47-2
- Requires coreutils or toybox
* Mon Sep 04 2017 Alexey Makhalov <amakhalov@vmware.com> 4.9.47-1
- Fix CVE-2017-11600
* Mon Aug 14 2017 Alexey Makhalov <amakhalov@vmware.com> 4.9.43-1
- Version update
- [feature] new sysctl option unprivileged_userns_clone
* Wed Aug 09 2017 Alexey Makhalov <amakhalov@vmware.com> 4.9.41-2
- [bugfix] Do not fallback to syscall from VDSO on clock_gettime(MONOTONIC)
- Fix CVE-2017-7542
* Mon Aug 07 2017 Alexey Makhalov <amakhalov@vmware.com> 4.9.41-1
- Version update
* Wed Jul 26 2017 Bo Gan <ganb@vmware.com> 4.9.38-3
- Fix initramfs triggers
* Thu Jul 20 2017 Alexey Makhalov <amakhalov@vmware.com> 4.9.38-2
- Disable scheduler beef up patch
* Tue Jul 18 2017 Alexey Makhalov <amakhalov@vmware.com> 4.9.38-1
- [feature] IP tunneling support (CONFIG_NET_IPIP=m)
- Fix CVE-2017-11176 and CVE-2017-10911
* Mon Jul 03 2017 Xiaolin Li <xiaolinl@vmware.com> 4.9.34-2
- Add libdnet-devel, kmod-devel and libmspack-devel to BuildRequires
* Wed Jun 28 2017 Alexey Makhalov <amakhalov@vmware.com> 4.9.34-1
- [feature] DM Delay target support
- Fix CVE-2017-1000364 ("stack clash") and CVE-2017-9605
* Thu Jun 8 2017 Alexey Makhalov <amakhalov@vmware.com> 4.9.31-1
- Fix CVE-2017-8890, CVE-2017-9074, CVE-2017-9075, CVE-2017-9076
    CVE-2017-9077 and CVE-2017-9242
* Thu Jun 1 2017 Alexey Makhalov <amakhalov@vmware.com> 4.9.30-2
- [feature] ACPI NFIT support (for PMEM type 7)
* Fri May 26 2017 Alexey Makhalov <amakhalov@vmware.com> 4.9.30-1
- Fix CVE-2017-7487 and CVE-2017-9059
* Wed May 17 2017 Vinay Kulkarni <kulkarniv@vmware.com> 4.9.28-2
- Enable IPVLAN module.
* Tue May 16 2017 Alexey Makhalov <amakhalov@vmware.com> 4.9.28-1
- .config: built ATA drivers in a kernel
* Wed May 10 2017 Alexey Makhalov <amakhalov@vmware.com> 4.9.27-1
- New pci=scan_all cmdline parameter to verify hardcoded pci-probe values
- pci-probe added more known values
- vmw_balloon late initcall
* Sun May 7 2017 Alexey Makhalov <amakhalov@vmware.com> 4.9.26-1
- Version update
- Use ordered rdtsc in clocksource_vmware
- .config: added debug info
- Removed version suffix from config file name
* Thu Apr 27 2017 Bo Gan <ganb@vmware.com> 4.9.24-2
- Support dynamic initrd generation
* Tue Apr 25 2017 Alexey Makhalov <amakhalov@vmware.com> 4.9.24-1
- Fix CVE-2017-6874 and CVE-2017-7618.
- .config: build nvme and nvme-core in kernel.
* Tue Feb 28 2017 Alexey Makhalov <amakhalov@vmware.com> 4.9.13-1
- Update to linux-4.9.13 to fix CVE-2017-5986 and CVE-2017-6074
- .config: enable PMEM support
- .config: disable vsyscall
* Thu Feb 09 2017 Alexey Makhalov <amakhalov@vmware.com> 4.9.9-1
- Update to linux-4.9.9 to fix CVE-2016-10153, CVE-2017-5546,
    CVE-2017-5547, CVE-2017-5548 and CVE-2017-5576.
- .config: added CRYPTO_FIPS and SYN_COOKIES support.
* Tue Jan 10 2017 Alexey Makhalov <amakhalov@vmware.com> 4.9.2-1
- Update to linux-4.9.2 to fix CVE-2016-10088
* Wed Dec 21 2016 Alexey Makhalov <amakhalov@vmware.com> 4.9.0-3
- .config: CONFIG_IPV6_MULTIPLE_TABLES=y
* Mon Dec 19 2016 Xiaolin Li <xiaolinl@vmware.com> 4.9.0-2
- BuildRequires Linux-PAM-devel
* Mon Dec 12 2016 Alexey Makhalov <amakhalov@vmware.com> 4.9.0-1
- Update to linux-4.9.0
* Thu Dec  8 2016 Alexey Makhalov <amakhalov@vmware.com> 4.4.35-4
- net-packet-fix-race-condition-in-packet_set_ring.patch
    to fix CVE-2016-8655
* Wed Nov 30 2016 Alexey Makhalov <amakhalov@vmware.com> 4.4.35-3
- Expand `uname -r` with release number
- Compress modules
* Tue Nov 29 2016 Alexey Makhalov <amakhalov@vmware.com> 4.4.35-2
- Added btrfs module
* Mon Nov 28 2016 Alexey Makhalov <amakhalov@vmware.com> 4.4.35-1
- Update to linux-4.4.35
- vfio-pci-fix-integer-overflows-bitmask-check.patch
    to fix CVE-2016-9083
* Tue Nov 22 2016 Alexey Makhalov <amakhalov@vmware.com> 4.4.31-4
- net-9p-vsock.patch
* Thu Nov 17 2016 Alexey Makhalov <amakhalov@vmware.com> 4.4.31-3
- tty-prevent-ldisc-drivers-from-re-using-stale-tty-fields.patch
    to fix CVE-2015-8964
* Tue Nov 15 2016 Alexey Makhalov <amakhalov@vmware.com> 4.4.31-2
- .config: add ip set support
- .config: add ipvs_{tcp,udp} support
- .config: add cgrup_{hugetlb,net_prio} support
* Thu Nov 10 2016 Alexey Makhalov <amakhalov@vmware.com> 4.4.31-1
- Update to linux-4.4.31
* Thu Nov 10 2016 Alexey Makhalov <amakhalov@vmware.com> 4.4.26-2
- .config: add ipvs modules for docker swarm
- .config: serial driver built in kernel
- serial-8250-do-not-probe-U6-16550A-fifo-size.patch - faster boot
* Fri Oct 21 2016 Alexey Makhalov <amakhalov@vmware.com> 4.4.26-1
- Update to linux-4.4.26
* Wed Oct 19 2016 Alexey Makhalov <amakhalov@vmware.com> 4.4.20-7
- net-add-recursion-limit-to-GRO.patch
* Tue Oct 18 2016 Alexey Makhalov <amakhalov@vmware.com> 4.4.20-6
- ipip-properly-mark-ipip-GRO-packets-as-encapsulated.patch
- tunnels-dont-apply-GRO-to-multiple-layers-of-encapsulation.patch
* Thu Oct  6 2016 Alexey Makhalov <amakhalov@vmware.com> 4.4.20-5
- .config: added ADM PCnet32 support
- vmci-1.1.4.0-use-32bit-atomics-for-queue-headers.patch
- vmci-1.1.5.0-doorbell-create-and-destroy-fixes.patch
- late_initcall for vmw_balloon driver
- Minor fixed in pv-ops patchset
* Mon Oct  3 2016 Alexey Makhalov <amakhalov@vmware.com> 4.4.20-4
- Package vmlinux with PROGBITS sections in -debuginfo subpackage
* Wed Sep 21 2016 Alexey Makhalov <amakhalov@vmware.com> 4.4.20-3
- Add PCIE hotplug support
- Switch processor type to generic
* Tue Sep 20 2016 Alexey Makhalov <amakhalov@vmware.com> 4.4.20-2
- Add -release number for /boot/* files
- Fixed generation of debug symbols for kernel modules & vmlinux
* Wed Sep  7 2016 Alexey Makhalov <amakhalov@vmware.com> 4.4.20-1
- Update to linux-4.4.20
- keys-fix-asn.1-indefinite-length-object-parsing.patch
* Thu Aug 25 2016 Alexey Makhalov <amakhalov@vmware.com> 4.4.8-11
- vmxnet3 patches to bumpup a version to 1.4.8.0
* Wed Aug 24 2016 Alexey Makhalov <amakhalov@vmware.com> 4.4.8-10
- .config: added NVME blk dev support
* Wed Aug 10 2016 Alexey Makhalov <amakhalov@vmware.com> 4.4.8-9
- Added VSOCK-Detach-QP-check-should-filter-out-non-matching-QPs.patch
* Wed Jul 20 2016 Alexey Makhalov <amakhalov@vmware.com> 4.4.8-8
- .config: added cgroups for pids,mem and blkio
* Mon Jul 11 2016 Alexey Makhalov <amakhalov@vmware.com> 4.4.8-7
- .config: added ip multible tables support
* Fri Jun 17 2016 Alexey Makhalov <amakhalov@vmware.com> 4.4.8-6
- patch: e1000e-prevent-div-by-zero-if-TIMINCA-is-zero.patch
- .config: disable rt group scheduling - not supported by systemd
* Fri May 27 2016 Alexey Makhalov <amakhalov@vmware.com> 4.4.8-5
- patch: REVERT-sched-fair-Beef-up-wake_wide.patch
* Wed May 25 2016 Alexey Makhalov <amakhalov@vmware.com> 4.4.8-4
- .config: added net_9p and 9p_fs
* Tue May 24 2016 Priyesh Padmavilasom <ppadmavilasom@vmware.com> 4.4.8-3
- GA - Bump release of all rpms
* Mon May 23 2016 Divya Thaluru <dthaluru@vmware.com> 4.4.8-2
- Added patches to fix CVE-2016-3134, CVE-2016-3135
* Fri May 13 2016 Alexey Makhalov <amakhalov@vmware.com> 4.4.8-1
- Update to linux-4.4.8
- Added net-Drivers-Vmxnet3-set-... patch
- Added e1000e module
* Tue Mar 29 2016 Alexey Makhalov <amakhalov@vmware.com> 4.2.0-19
- Support kmsg dumping to vmware.log on panic
- sunrpc: xs_bind uses ip_local_reserved_ports
* Thu Mar 24 2016 Alexey Makhalov <amakhalov@vmware.com> 4.2.0-18
- Apply photon8 config (+stack protector regular)
- pv-ops patch: added STA support
- Added patches from generic kernel
* Wed Mar 09 2016 Harish Udaiya Kumar <hudaiyakumar@vmware.com> 4.2.0-17
- Enable ACPI hotplug support in kernel config
* Sun Feb 14 2016 Alexey Makhalov <amakhalov@vmware.com> 4.2.0-16
- veth patch: don’t modify ip_summed
* Mon Feb 08 2016 Alexey Makhalov <amakhalov@vmware.com> 4.2.0-15
- Double tcp_mem limits, patch is added.
* Wed Feb 03 2016 Anish Swaminathan <anishs@vmware.com>  4.2.0-14
- Fixes for CVE-2015-7990/6937 and CVE-2015-8660.
* Fri Jan 22 2016 Alexey Makhalov <amakhalov@vmware.com> 4.2.0-13
- Fix for CVE-2016-0728
* Wed Jan 13 2016 Alexey Makhalov <amakhalov@vmware.com> 4.2.0-12
- CONFIG_HZ=250
- Disable sched autogroup.
* Tue Jan 12 2016 Mahmoud Bassiouny <mbassiouny@vmware.com> 4.2.0-11
- Remove rootfstype from the kernel parameter.
* Tue Dec 15 2015 Alexey Makhalov <amakhalov@vmware.com> 4.2.0-10
- Skip rdrand reseed to improve boot time.
- .config changes: jolietfs(m), default THP=always, hotplug_cpu(m)
* Tue Nov 17 2015 Alexey Makhalov <amakhalov@vmware.com> 4.2.0-9
- nordrand cmdline param is removed.
- .config: + serial 8250 driver (M).
* Fri Nov 13 2015 Mahmoud Bassiouny <mbassiouny@vmware.com> 4.2.0-8
- Change the linux image directory.
* Tue Nov 10 2015 Alexey Makhalov <amakhalov@vmware.com> 4.2.0-7
- Get LAPIC timer frequency from HV, skip boot time calibration.
- .config: + dummy net driver (M).
* Mon Nov 09 2015 Alexey Makhalov <amakhalov@vmware.com> 4.2.0-6
- Rename subpackage dev -> devel.
- Added the build essential files in the devel subpackage.
- .config: added genede driver module.
* Wed Oct 28 2015 Alexey Makhalov <amakhalov@vmware.com> 4.2.0-5
- Import patches from kernel2 repo.
- Added pv-ops patch (timekeeping related improvements).
- Removed unnecessary cmdline params.
- .config changes: elevator=noop by default, paravirt clock enable,
    initrd support, openvswitch module, x2apic enable.
* Mon Sep 21 2015 Alexey Makhalov <amakhalov@vmware.com> 4.2.0-4
- CDROM modules are added.
* Thu Sep 17 2015 Alexey Makhalov <amakhalov@vmware.com> 4.2.0-3
- Fix for 05- patch (SVGA mem size)
- Compile out: pci hotplug, sched smt.
- Compile in kernel: vmware balloon & vmci.
- Module for efi vars.
* Fri Sep 4 2015 Alexey Makhalov <amakhalov@vmware.com> 4.2.0-2
- Hardcoded poweroff (direct write to piix4), no ACPI is required.
- sd.c: Lower log level for "Assuming drive cache..." message.
* Tue Sep 1 2015 Alexey Makhalov <amakhalov@vmware.com> 4.2.0-1
- Update to linux-4.2.0. Enable CONFIG_EFI
* Fri Aug 28 2015 Alexey Makhalov <amakhalov@vmware.com> 4.1.3-5
- Added MD/LVM/DM modules.
- Pci probe improvements.
* Fri Aug 14 2015 Alexey Makhalov <amakhalov@vmware.com> 4.1.3-4
- Use photon.cfg as a symlink.
* Thu Aug 13 2015 Alexey Makhalov <amakhalov@vmware.com> 4.1.3-3
- Added environment file(photon.cfg) for a grub.
* Tue Aug 11 2015 Alexey Makhalov <amakhalov@vmware.com> 4.1.3-2
- Added pci-probe-vmware.patch. Removed unused modules. Decreased boot time.
* Tue Jul 28 2015 Alexey Makhalov <amakhalov@vmware.com> 4.1.3-1
- Initial commit. Use patchset from Clear Linux.
