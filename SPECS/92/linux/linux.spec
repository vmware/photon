%global build_if %{photon_subrelease} >= 91
%global security_hardening none
%global __cmake_in_source_build 0
%global lkcm_version 6.12

# SBAT generation of "linux.photon" component
%define linux_photon_generation 1

# Do not add unique suffix to *.ko.debug files
# If _unique_debug_names defined, then __debug_install_post expands
# *.ko to *.ko-<version>-<release>.<arch>.debug.
# Undefining this option keeps filenames simple: *.ko.debug.
# This is what crash utility is looking for.
%undefine _unique_debug_names

# __debug_install_post extracts debug-info from modules. We need to
# specify option for any customizations.
%define _find_debuginfo_opts --keep-section '.BTF'

# FIPS flags: fips, canister_build, canister_usage, acvp_build.
# "fips" - declaring whether or not to build FIPS compliant kernel with crypto
# canister. When fips=0, it is a regular kernel build without the canister,
# canister_* values are ignored in this case. When fips=1 there are 2 possible
# build types:
# 1. canister_build=1 - build the canister and use it.
# 2. canister_build=0 - link with prebuilt canister object file.
#
# In both cases when fips=1, we use out of tree jent tarball.
#
# acvp_build=1 defines a special build of the canister for FIPS certification.
# It enforces fips=1 and works with canister_build(dev) or canister_usage (prod)
#
# kat_build=1 defines a non-production canister build used for CMVP_DEMO during FIPS certification.
# It includes additional debug prints in the cryptographic algorithm paths to display API flow
# and return statuses during ACVP testing.
# It also intentionally tampers the self-tests to simulate the broken KAT scenario required
# during the FIPS certification process.
# It enforces acvp_build=1 and canister_build=1.
#
# canister_usage is derived variable and can not be directly set.
# canister_usage=!canister_build, iff fips=1

%ifarch x86_64
%define arch x86_64
%define archdir x86
%global fips 1
%endif

%ifarch aarch64
%define arch arm64
%define archdir arm64
%global fips 0
%endif

%if 0%{?kat_build}
%global acvp_build 1
%global canister_build 1
%endif

%ifarch x86_64
%if 0%{?acvp_build}
%global fips 1
%endif
%endif

# acvp_build and kat_build are x86_64-only: the canister they certify is
# arch/x86 crypto and the only ACVP config is config_x86_64_acvp. Refuse them
# on any other architecture instead of building with x86_64 inputs.
%ifnarch x86_64
%if 0%{?acvp_build} || 0%{?kat_build}
%{error:acvp_build and kat_build are x86_64-only; refusing to build for %{_target_cpu}}
%endif
%endif

# Set default FIPS flags
%if 0%{?fips}
%global fips_plugins 1
%if 0%{?canister_build}
%global canister_usage 0
# This is the last certified canister version
# Remove below line when building a new canister
%define fips_certified_kernel_version 6.12.60-18.ph5
%else
%global canister_usage 1
%endif
%else
%global canister_usage 0
%global canister_build 0
%endif

Summary:        Kernel
Name:           linux
Version:        6.12.123
Release:        7%{?acvp_build:.acvp}%{?kat_build:.kat}%{?dist}
URL:            http://www.kernel.org/
Group:          System Environment/Kernel
Vendor:         VMware, Inc.
Distribution:   Photon

%define uname_r %{version}-%{release}
%define _modulesdir /lib/modules/%{uname_r}

Source0:        http://www.kernel.org/pub/linux/kernel/v6.x/linux-%{version}.tar.xz
Source1:        config_%{_arch}
Source2:        initramfs.trigger

%define ena_version 2.17.4
Source3:        https://github.com/amzn/amzn-drivers/archive/refs/tags/ena_linux_%{ena_version}.tar.gz

%define efa_version 3.4.1
Source4:        https://github.com/amzn/amzn-drivers/archive/refs/tags/efa_linux_%{efa_version}.tar.gz

# shared canister/.config handling, also included by linux-esx.spec
Source5:        canister_config.inc
# contains pre, postun, filetriggerun tasks
Source6:        scriptlets.inc
Source7:        check_for_config_applicability.inc

Source18:       spec_install_post.inc
Source19:       %{name}-dracut-%{_arch}.conf
Source20:       photon_sb2020.pem
Source21:       photon_km_2025.pem

%ifarch x86_64
# Secure Boot
Source25:       linux-sbat.csv.in
%endif

Source30: Makefile.viomem
Source31: viomem.c
Source56: kernel_cve_patches.inc

Source55: license.txt
%include %{SOURCE55}

%if 0%{?fips}
%define jent_name photon-jitterentropy-v6.12
%define jent_rel_ver 3
Source10000:       %{jent_name}-%{jent_rel_ver}.tar.gz

Source10001: jitterentropy_canister_wrapper.c
Source10002: jitterentropy_canister_wrapper.h
Source10003: jitterentropy_canister_wrapper_asm.S

%if 0%{?canister_usage}
%define fips_canister_version 6.12.60-18.2.ph5
%define ExtraBuildRequiresSansSnapshot linux-fips-canister = %{fips_canister_version}
BuildRequires:       linux-fips-canister = %{fips_canister_version}
%endif

Source10101: fips_canister_wrapper.c
Source10102: fips_canister_wrapper.h
Source10104: fips_canister_wrapper_common.h
Source10105: fips_canister_wrapper_internal.h
Source10106: fips_canister_wrapper_internal.c

Source10300: jitterentropy_rng_proxy.c
%endif

%if 0%{?canister_build}
Source11000: partial_reloc.c
Source11001: fips_integrity.c
Source11002: fips_integrity.h
Source11003: update_canister_hmac.sh
Source11004: canister_combine.lds
Source11005: gen_canister_relocs.c
Source11500: check_kernel_struct_in_canister.inc
%endif

%if 0%{?acvp_build}
Source12000: config_x86_64_acvp
Source12001: check_for_acvp_config_applicability.inc
%endif

# common [0..49]
Patch0: confdata-format-change-for-split-script.patch
Patch1: net-Double-tcp_mem-limits.patch
Patch2: SUNRPC-xs_bind-uses-ip_local_reserved_ports.patch
Patch3: 9p-transport-for-9p.patch
Patch4: 9p-trans_fd-extend-port-variable-to-u32.patch
Patch5: vsock-delay-detach-of-QP-with-outgoing-data-59.patch
# RDRAND-based RNG driver to enhance the kernel's entropy pool:
Patch6: 0001-hwrng-rdrand-Add-RNG-driver-based-on-x86-rdrand-inst.patch
# Enable CGROUP Stat show for V1
Patch7: 0001-cgroup-v1-cgroup_stat-support.patch

# Expose Photon kernel macros to identify kernel flavor and version
Patch9:  0001-kbuild-Makefile-Introduce-macros-to-distinguish-Phot.patch
Patch10: 0002-linux-Makefile-Add-kernel-flavor-info-to-the-generat.patch

# ttyXRUSB support
Patch11: usb-acm-exclude-exar-usb-serial-ports-nxt.patch
#HyperV patches
Patch12: vmbus-Don-t-spam-the-logs-with-unknown-GUIDs.patch

# TODO: Is CONFIG_HYPERV_VSOCKETS the same?
#Patchx: 0014-hv_sock-introduce-Hyper-V-Sockets.patch
Patch13: 0001-fork-add-sysctl-to-disallow-unprivileged-CLONE_NEWUS.patch
# Out-of-tree patches from AppArmor:
Patch14: 0001-apparmor-patch-to-provide-compatibility-with-v2.x-ne.patch
Patch15: 0002-apparmor-af_unix-mediation.patch

Patch16: Performance-over-security-model.patch

Patch17: 0001-mm-add-provision-to-disable-CONFIG_PER_VMA_LOCK.patch

# VMware-specific patch to enable turbostat to work on ESXi
Patch19: 0001-tools-power-turbostat-Skip-some-CPUID-checks-if-runn.patch

# Allow PCI resets to be disabled from vfio_pci_core module
Patch21: 0001-drivers-vfio-pci-Add-kernel-parameter-to-allow-disab.patch
# Add PCI quirk to allow multiple devices under the same virtual PCI bridge
# to be put into separate IOMMU groups on ESXi.
Patch22: 0001-Add-PCI-quirk-for-VMware-PCIe-Root-Port.patch

# Upstream fix to properly handle PNP0C01/PNP0C02 device.
Patch23: 0001-ACPI-PNP-Drop-PNP0C01-and-PNP0C02-from-acpi_pnp_devi.patch

Patch26: 0001-alloc_tag-avoid-current-alloc_tag-manipulations-when.patch

Patch28: 0001-vmgenid-expose-vmgenid-via-sysfs.patch

Patch29: 0001-randomize_kstack-Unify-random-source-across-arches.patch

Patch30: 0001-sched_info_enqueue-don-t-update-last_queued-on-delay.patch

# Improve small copy_to/from_user performance on CPUs without FSRM
Patch31: 0001-x86-bring-back-unrolled-loop-for-small-sizes-without.patch
Patch32: 0001-x86-only-clobber-registers-in-the-unrolled-case.patch
# sched/debug: Fix avg_vruntime() usage
Patch33: 0001-sched-debug-Fix-avg_vruntime-usage.patch

%ifarch x86_64
# VMW: [50..60]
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
Patch59: 0003-Verify-SBAT-on-kexec.patch
%endif

#Secure:
Patch61: 0001-gcc-rap-plugin-with-kcfi.patch
Patch62: 0002-objtool-Return-error-in-case-of-failures.patch
Patch63: 0004-Fix-PAX-function-pointer-overwritten-for-tasklet-cal.patch

# vmxnet3
Patch65: 0001-vmxnet3_support_higher_link_speeds_from_vmxnet3_v9.patch

# Backward compatibility
%if "%{dist}" == ".ph5"
Patch71: 0001-block-Fix-validation-of-ioprio-level.patch
%endif

# CVE patches — see kernel_cve_patches.inc (range 3000–3999)
%include %{SOURCE56}

%ifarch aarch64
# aarch specific patches [200..219]
# Rpi of_configfs patches
Patch201: 0001-OF-DT-Overlay-configfs-interface.patch
# Rpi fan driver
# arm64 hypervisor detection and kmsg dumper
Patch205: 0001-x86-hyper-generalize-hypervisor-type-detection.patch
Patch206: 0002-arm64-Generic-hypervisor-type-detection-for-arm64.patch
Patch207: 0003-arm64-VMware-hypervisor-detection.patch
Patch208: 0004-arm64-kmsg-dumper-for-VMware-hypervisor.patch
Patch209: 0005-scsi-vmw_pvscsi-add-arm64-support.patch
Patch210: 0006-vmxnet3-build-only-for-x86-and-arm64.patch
Patch211: 0005-vmw_balloon-add-arm64-support.patch
Patch212: 0001-vmw_vmci-arm64-support-memory-ordering.patch
# Report guest crash to vmware hypervisor
Patch213: 0001-arm64-report-guest-crash-to-vmware-hypervisor.patch
%endif

# perf: off-cpu sample
Patch221: 0001-perf-core-add-logic-to-collect-off-cpu-sample.patch
Patch222: 0002-perf-record-add-options-to-off-cpu.patch
Patch223: 0003-perf-display-off-cpu-samples.patch

# tools: fix for new glibc
Patch230: 0001-perf-disasm-Constify-variables-storing-the-result-of.patch
Patch231: 0002-perf-metricgroup-Constify-variables-storing-the-resu.patch
Patch232: 0003-perf-strlist-Don-t-write-to-const-memory.patch
Patch233: 0004-perf-session-Don-t-write-to-memory-pointed-to-a-cons.patch
Patch234: 0005-perf-trace-event-Constify-variables-storing-the-resu.patch
Patch235: 0006-perf-units-Constify-variables-storing-the-result-of-.patch
Patch236: 0007-perf-time-utils-Constify-variables-storing-the-resul.patch
Patch237: 0008-perf-demangle-java-Constify-variables-storing-the-re.patch
Patch238: 0009-perf-bpf-event-Constify-variables-storing-the-result.patch
Patch239: 0010-perf-jitdump-Constify-variables-storing-the-result-o.patch
Patch240: 0011-perf-list-Remove-unused-sep-variable.patch
Patch241: 0012-perf-diff-Constify-strchr-return-variables.patch
Patch242: 0013-perf-tools-Use-const-for-variables-receiving-str-str.patch
Patch243: 0014-perf-trace-Don-t-change-const-char-strings.patch
Patch244: 0015-perf-list-Don-t-write-to-const-memory.patch
Patch245: 0016-perf-trace-Deal-with-compiler-const-checks.patch
Patch246: 0017-perf-print-events-Fix-compiler-issues-with-newer-gil.patch
Patch247: 0018-perf-list-Signal-changing-const-memory-is-ok.patch
Patch248: 0019-perf-tools-Remove-unused-color_fwrite_lines.patch

%ifarch x86_64
# AWS: [300..339]
Patch301: 0001-scsi-sd_revalidate_disk-prevent-NULL-ptr-deref.patch
Patch302: 0007-xen-manage-keep-track-of-the-on-going-suspend-mode.patch
Patch303: 0008-xen-manage-introduce-helper-function-to-know-the-on-.patch
Patch304: 0009-xenbus-add-freeze-thaw-restore-callbacks-support.patch
Patch305: 0010-x86-xen-Introduce-new-function-to-map-HYPERVISOR_sha.patch
Patch306: 0011-x86-xen-add-system-core-suspend-and-resume-callbacks.patch
Patch307: 0012-xen-blkfront-add-callbacks-for-PM-suspend-and-hibern.patch
Patch308: 0013-xen-netfront-add-callbacks-for-PM-suspend-and-hibern.patch
Patch309: 0014-xen-time-introduce-xen_-save-restore-_steal_clock.patch
Patch310: 0015-x86-xen-save-and-restore-steal-clock.patch
Patch311: 0016-xen-events-add-xen_shutdown_pirqs-helper-function.patch
Patch312: 0017-x86-xen-close-event-channels-for-PIRQs-in-system-cor.patch
Patch313: 0018-PM-hibernate-update-the-resume-offset-on-SNAPSHOT_SE.patch
Patch314: 0020-xen-blkfront-Fixed-blkfront_restore-to-remove-a-call.patch
Patch315: 0021-x86-tsc-avoid-system-instability-in-hibernation.patch
Patch316: 0022-block-xen-blkfront-consider-new-dom0-features-on-res.patch
Patch317: 0023-xen-restore-pirqs-on-resume-from-hibernation.patch
Patch318: 0024-xen-Only-restore-the-ACPI-SCI-interrupt-in-xen_resto.patch
Patch319: 0026-xen-netfront-call-netif_device_attach-on-resume.patch
Patch320: 0054-xen-Restore-xen-pirqs-on-resume-from-hibernation.patch
Patch321: 0055-block-xen-blkfront-bump-the-maximum-number-of-indire.patch
Patch322: 0185-Introduce-page-touching-DMA-ops-binding.patch
Patch323: 0444-drivers-base-memory-use-MHP_MEMMAP_ON_MEMORY-from-th.patch
Patch324: 0490-Correct-read-overflow-in-page-touching-DMA-ops-bindi.patch

%endif

#HCX-Patches
Patch701: 0001-Active-probing-of-dst-mac-of-unknown-unicast.patch
Patch702: 0002-Skip-IP_ECN_decapsulate-for-gretap-devices.patch
Patch703: 0003-Handle-ipsec-in-ipip-more-correctly.patch
Patch704: 0004-De-cap-fou-traffic-into-correct-tunnel-device-s.patch
Patch705: 0005-Add-unknown-fou-tracking-to-kernel.patch
Patch706: 0006-Add-support-for-mac-flapping-and-long-mac-flapping-p.patch
Patch707: 0007-vmxnet3-Avoid-fragmentation-by-giving-each-vmxnet3-d.patch
Patch708: 0008-RPS-flow-balance.patch
Patch709: 0009-add-mss-clamp-support-to-gretap-baseimage.patch
Patch710: 0010-iptunnel-mark-xfrm-multi-parts.patch
Patch711: 0011-disable-pskb_inet_may_pull-in-tunnel.patch
Patch712: 0012-gre_tap-interface-mss_clamp-support.patch
Patch713: 0013-rps_cpus-skip-receive-packets-queuing-to-only-housek.patch
Patch714: 0014-Introduce-xfrm_dst-cache-mechanism-to-reuse-xfrm_dst.patch
Patch715: 0015-rcutree-Adding-rcu_max_blimit-rcutree-param.patch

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

# Canister build patches
%if 0%{?canister_build}
# Below patches are specific to canister_build flag
Patch11000: 1000-FIPS-canister-creation.patch
Patch11001: 1001-aesni_intel-Remove-static-call.patch
Patch11002: 1002-Disable-retpoline_sites-and-return_sites-sections-in.patch
# Patch to remove urandom usage in drbg and ecc modules
Patch11003: 1003-FIPS-crypto-drbg-Jitterentropy-RNG-as-the-only-RND.patch
Patch11004: 1004-Move-__bug_table-section-to-fips_canister_wrapper.patch
Patch11005: 1005-crypto-Remove-EXPORT_SYMBOL-EXPORT_SYMBOL_GPL-from-c.patch
Patch11006: 1006-Move-kernel-structures-usage-from-canister-to-wrappe.patch
Patch11007: 1007-ecc-Add-pairwise-consistency-test-for-every-generate.patch
Patch11008: 1008-Add-ghash-accelerator.patch
Patch11009: 1009-Handle-approved-and-non-approved-services.patch
Patch11010: 1010-rsa-pkcs1pad-Add-invalid_hash_len-check-in-sign-veri.patch
Patch11011: 1011-sha1-Do-not-register-sha1-to-crypto-backend-when-fip.patch
Patch11012: 1012-Add-shasums-accelerators.patch
Patch11013: 1013-Disable-ret-sites-section-in-x86-shasum-object-files.patch
# Patch to invoke crypto self-tests and add missing test vectors to testmgr
Patch11015: 1015-FIPS-crypto-self-tests.patch
# Disable alloc_hook_tags if MEM_PROFILING is disabled
Patch11016: 1016-linux-canister-Eliminate-codetag-and-other-taggings-.patch
# CVE-2026-64313 fix was applied on canister v6.12.60-18.1.
# Below entry is kept for future reference
# 0001-crypto-ecc-Fix-carry-overflow-in-vli-multiplication.patch
%endif

# ACVP special builds
%if 0%{?acvp_build:1}
#ACVP test harness patches.
Patch12000:       0001-crypto-AF_ALG-add-sign-verify-API.patch
Patch12001:       0002-crypto-AF_ALG-add-setpubkey-setsockopt-call.patch
Patch12002:       0003-crypto-AF_ALG-add-asymmetric-cipher.patch
Patch12003:       0004-crypto-AF_ALG-add-DH-keygen-ssgen-API.patch
Patch12004:       0005-crypto-AF_ALG-add-DH-param-ECDH-curve-setsockopt.patch
Patch12005:       0006-crypto-AF_ALG-eliminate-code-duplication.patch
Patch12006:       0007-crypto-AF_ALG-add-KPP-support.patch
Patch12007:       0008-crypto-AF_ALG-add-ECC-support.patch
Patch12008:       0009-DRBG-Fix-issues-with-DRBG.patch
Patch12009:       0011-sock-Remove-sendpage-in-favour-of-sendmsg-MSG_SPLICE.patch
Patch12010:       0012-jitterentropy-kcapi-Support-for-sample-collection.patch
Patch12011:       0013-Jitterentropy-Add-char-dev-interface-for-jent-osr.patch
Patch12012:       0014-jitterentropy-Add-prototype-for-sample-collection.patch
%endif

# KAT special builds
%if 0%{?kat_build}
Patch12013:       0001-Crypto-Tamper-KAT-PCT-and-Integrity-Test.patch
Patch12014:       0015-crypto-api-return-status-prints-for-LKCM6-demo.patch
%endif

BuildRequires:  bc
BuildRequires:  mpc-devel
BuildRequires:  kmod-devel
BuildRequires:  glib-devel
BuildRequires:  elfutils-devel
BuildRequires:  openssl-devel
BuildRequires:  procps-ng-devel
BuildRequires:  audit-devel
BuildRequires:  elfutils-libelf-devel
BuildRequires:  binutils-devel
BuildRequires:  xz-devel
BuildRequires:  slang-devel
BuildRequires:  python3-devel
BuildRequires:  python3-setuptools
BuildRequires:  cmake
BuildRequires:  bison
BuildRequires:  dwarves-devel
BuildRequires:  gmp-devel
BuildRequires:  mpfr-devel
BuildRequires:  libtraceevent-devel
BuildRequires:  clang-devel
BuildRequires:  readline-devel
%if 0%{?fips_plugins}
BuildRequires:  gcc >= 12.2.0-6
%endif

%ifarch x86_64
BuildRequires:  pciutils-devel
BuildRequires:  libcap-devel
# Requirements for signing artifacts
%if "%{?signing_script}" != ""
%define network_required 1
BuildRequires:  ca-certificates-pki
BuildRequires:  python3-requests
%endif
%endif

BuildRequires:  gdb

Requires: kmod
Requires: filesystem
Requires(pre):    coreutils
Requires(preun):  coreutils
Requires(post):   coreutils
Requires(postun): coreutils

Obsoletes:  linux-aws
Obsoletes:  linux-secure
Provides:   linux-secure

%description
The Linux package contains the Linux kernel.
# Enable post FIPS certification
%if 0
This kernel is FIPS certified.
%endif

%package devel
Summary:        Kernel Dev
Group:          System Environment/Kernel
Requires:       %{name} = %{version}-%{release}
Requires:       python3 gawk dwarves-devel
%description devel
The Linux package contains the Linux kernel dev files

%package drivers-gpu
Summary:        Kernel GPU Drivers
Group:          System Environment/Kernel
Requires:       %{name} = %{version}-%{release}
%description drivers-gpu
The Linux package contains the Linux kernel drivers for GPU

%package drivers-sound
Summary:        Kernel Sound modules
Group:          System Environment/Kernel
Requires:       %{name} = %{version}-%{release}
%description drivers-sound
The Linux package contains the Linux kernel sound support

%package docs
Summary:        Kernel docs
Group:          System Environment/Kernel
Requires:       python3
Requires:       %{name} = %{version}-%{release}
%description docs
The Linux package contains the Linux kernel doc files

%package tools
Summary:        This package contains the 'perf' performance analysis tools for Linux kernel
Group:          System/Tools
Requires:       audit elfutils-libelf binutils-libs
Requires:       xz-libs
Requires:       slang
Requires:       python3
Requires:       traceevent-plugins
%ifarch x86_64
Requires:       pciutils
%endif
%description tools
This package contains kernel tools like perf, turbostat and cpupower.

%package python3-perf
Summary:        Python bindings for applications that will manipulate perf events.
Group:          Development/Libraries
Requires:       linux-tools = %{version}-%{release}
Requires:       python3

%description python3-perf
This package provides a module that permits applications written in the
Python programming language to use the interface to manipulate perf events.

%package -n bpftool
Summary:    Inspection and simple manipulation of eBPF programs and maps
Group:      Development/Libraries
Requires:   linux-tools = %{version}-%{release}

%description -n bpftool
This package contains the bpftool, which allows inspection and simple
manipulation of eBPF programs and maps.

%if 0%{?canister_build}
%package fips-canister
Summary:       FIPS canister tarball
Group:         System Environment/Kernel
%description fips-canister
The kernel fips-canister
%endif

%prep
# Using autosetup is not feasible
%setup -q -n linux-%{version}
# Using autosetup is not feasible
%setup -q -T -D -b 3 -n linux-%{version}
# Using autosetup is not feasible
%setup -q -T -D -b 4 -n linux-%{version}

# Apply CVE patches first
%autopatch -p1 -m3000 -M3999

# common
%autopatch -p1 -m0 -M49

%ifarch x86_64
# VMW x86
%autopatch -p1 -m50 -M60
%endif

#Secure
%autopatch -p1 -m61 -M63

# vmxnet3
%autopatch -p1 -m65 -M66

# Backward compatibility
%if "%{dist}" == ".ph5"
%autopatch -p1 -m71 -M71
%endif

%ifarch aarch64
# aarch64 patches
%autopatch -p1 -m200 -M219
%endif

%autopatch -p1 -m221 -M248

%ifarch x86_64
# AWS x86
%autopatch -p1 -m300 -M339
%endif

%autopatch -p1 -m701 -M715

# Jitterentropy support and FIPS compliance
%autopatch -p1 -m10000 -M10000

# prep for viomem out-of-tree module
mkdir -p ../viomem
pushd ../viomem
cp %{SOURCE30} Makefile
cp %{SOURCE31} .
popd

%if 0%{?fips}

# Using autosetup is not feasible
%setup -q -T -D -b 10000 -n linux-%{version}

cp -rf ../%{jent_name}/ crypto/
rm crypto/jitterentropy-kcapi.c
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

# Clean the build tree. It must be done before copying the canister.
%make_build mrproper

%if 0%{?canister_usage}
tar -xvf /usr/lib/fips-canister/fips-canister-%{fips_canister_version}.tar.bz2
# fips_canister.o is mentioned in obj-y. So, Makefile.modpost expects
# corresponding .cmd file. Empty content is ok, since we are not going
# to rebuild it.
touch crypto/.fips_canister.o.cmd
%endif

%if 0%{?canister_build}
%autopatch -p1 -m11000 -M11017
cp %{SOURCE11000} crypto/
cp %{SOURCE11001} crypto/
cp %{SOURCE11002} crypto/
install -m 755 %{SOURCE11003} crypto/
cp %{SOURCE11004} crypto/
cp %{SOURCE11005} crypto/
sed -i "0,/FIPS_CANISTER_VERSION.*$/s/FIPS_CANISTER_VERSION.*$/FIPS_CANISTER_VERSION \"%{lkcm_version}\"/" crypto/fips_integrity.c
sed -i "0,/FIPS_KERNEL_VERSION.*$/s/FIPS_KERNEL_VERSION.*$/FIPS_KERNEL_VERSION \"%{fips_certified_kernel_version}\"/" crypto/fips_integrity.c
%endif

%if 0%{?acvp_build:1}
# ACVP test harness patches.
%autopatch -p1 -m12000 -M12012
%endif

%if 0%{?kat_build:1}
%autopatch -p1 -m12013 -M12014
%endif

cp %{SOURCE1} .config

cat %{SOURCE20} %{SOURCE21} > photon-cert-bundle.pem

sed -i 's/CONFIG_LOCALVERSION=""/CONFIG_LOCALVERSION="-%{release}"/' .config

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

%include %{SOURCE5}

%ifarch x86_64
sed -e "s,@@NAME@@,%{name},g" \
    -e "s,@@VERSION_RELEASE@@,%{version}-%{release},g" \
    -e "s,@@LINUX_PH_GEN@@,%{linux_photon_generation},g" \
    %{SOURCE25} > linux-sbat.csv
%endif

%if 0%{?acvp_build}
cp %{SOURCE12000} .config_acvp
%include %{SOURCE12001}
%else
%include %{SOURCE7}
%endif

# Set/add CONFIG_CROSS_COMPILE= if needed
if [ %{_host} != %{_build} ]; then
grep -q CONFIG_CROSS_COMPILE= .config && sed -i '/^CONFIG_CROSS_COMPILE=/c\CONFIG_CROSS_COMPILE="%{_host}-"' .config || \
  echo 'CONFIG_CROSS_COMPILE="%{_host}-"' >> .config
fi

%build
%make_build KBUILD_BUILD_VERSION="1-photon" \
    KBUILD_BUILD_HOST="photon" ARCH=%{arch}

bldroot="${PWD}"

ARCH_FLAGS="EXTRA_CFLAGS=-Wno-error=deprecated-declarations"

%make_build ARCH=%{arch} -C tools \
        PYTHON=python3 $ARCH_FLAGS \
        perf

ARCH_FLAGS+=" EXTRA_CFLAGS+=-DHAVE_LIBBPF_SUPPORT"
ARCH_FLAGS+=" EXTRA_CFLAGS+=-DBUILD_BPF_SKEL"

%make_build ARCH=%{arch} -C tools \
        PYTHON=python3 $ARCH_FLAGS \
        bpf

# Verify perf has no dependency on libunwind
tools/perf/perf -vv | grep libunwind | grep OFF
tools/perf/perf -vv | grep dwarf | grep on

%ifarch x86_64
# Build turbostat and cpupower
%make_build ARCH=%{arch} -C tools \
    PYTHON=python3 \
    turbostat cpupower
%endif

# build ENA module
pushd ../amzn-drivers-ena_linux_%{ena_version}/kernel/linux/ena
cp configure.sh ena-conf.sh
./ena-conf.sh --kernel-dir ${bldroot}
%make_build -C ${bldroot} M="${PWD}" modules
popd

# build EFA module
pushd ../amzn-drivers-efa_linux_%{efa_version}/kernel/linux/efa
mkdir -p build && cd build
%{cmake} -DKERNEL_DIR=${bldroot} ..
%{cmake_build}
popd

# build viomem module
pushd ../viomem
%make_build -C ${bldroot} M="${PWD}" modules
popd

%if 0%{?canister_build}
%include %{SOURCE11500}
%endif

%install
%if 0%{?canister_build}
install -vdm 755 %{buildroot}%{_libdir}/fips-canister/
tar -cvjf %{buildroot}%{_libdir}/fips-canister/fips-canister-%{version}-%{release}.tar.bz2 \
   crypto/fips_canister.o \
   crypto/fips_canister-kallsyms
%endif

install -vdm 755 %{buildroot}%{_sysconfdir}
install -vdm 755 %{buildroot}/boot
install -vdm 755 %{buildroot}%{_docdir}/linux-%{uname_r}
install -vdm 755 %{buildroot}%{_usrsrc}/linux-headers-%{uname_r}
install -vdm 755 %{buildroot}%{_libdir}/debug/%{_modulesdir}

%make_build ARCH=%{arch} \
    INSTALL_MOD_PATH=%{buildroot} \
    modules_install

# install ENA module
bldroot="${PWD}"
pushd ../amzn-drivers-ena_linux_%{ena_version}/kernel/linux/ena
%make_build -C ${bldroot} M="${PWD}" \
    INSTALL_MOD_PATH=%{buildroot} \
    modules_install
popd

# install EFA module
bldroot="${PWD}"
pushd ../amzn-drivers-efa_linux_%{efa_version}/kernel/linux/efa/build/src
%make_build -C ${bldroot} M="${PWD}" \
    INSTALL_MOD_PATH=%{buildroot} \
    modules_install
popd

# install viomem module
pushd ../viomem
%make_build -C ${bldroot} M="${PWD}" \
    INSTALL_MOD_PATH=%{buildroot} \
    INSTALL_MOD_DIR=extra \
    modules_install
popd

%ifarch x86_64
# Verify for build-id match
# We observe different IDs sometimes
# TODO: debug it
ID1=$(readelf -n vmlinux | grep "Build ID")
./scripts/extract-vmlinux arch/x86/boot/bzImage > extracted-vmlinux
ID2=$(readelf -n extracted-vmlinux | grep "Build ID")
if [ "$ID1" != "$ID2" ] ; then
  echo "ERROR: Build IDs do not match" >&2
  echo "ID1: $ID1"
  echo "ID2: $ID2"
  exit 1
fi
install -vm 644 arch/x86/boot/bzImage %{buildroot}/boot/vmlinuz-%{uname_r}
%if "%{?signing_script}" != ""
%{signing_script} --file_type pe \
      --config_file %{signing_params} \
      --auth_file %{signing_auth} \
      --artifact %{buildroot}/boot/vmlinuz-%{uname_r}
%endif
%endif

%ifarch aarch64
install -vm 644 arch/arm64/boot/Image %{buildroot}/boot/vmlinuz-%{uname_r}
%endif

# Restrict the permission on System.map-X file
install -vm 400 System.map %{buildroot}/boot/System.map-%{uname_r}
install -vm 644 .config %{buildroot}/boot/config-%{uname_r}
cp -r Documentation/* %{buildroot}%{_docdir}/linux-%{uname_r}

%if 0%{?_enable_debug_packages}
install -vm 644 vmlinux %{buildroot}%{_libdir}/debug/%{_modulesdir}/vmlinux-%{uname_r}
# `perf test vmlinux` needs it
ln -sv vmlinux-%{uname_r} %{buildroot}%{_libdir}/debug/%{_modulesdir}/vmlinux
%endif

cat > %{buildroot}/boot/linux-%{uname_r}.cfg << "EOF"
# GRUB Environment Block
photon_cmdline=init=/lib/systemd/systemd ro loglevel=3 quiet loadpin.enabled=0 audit=1 slab_nomerge
photon_linux=vmlinuz-%{uname_r}
photon_initrd=initrd.img-%{uname_r}
EOF

# Register myself to initramfs
mkdir -p %{buildroot}%{_sharedstatedir}/initramfs/kernel

# Cleanup dangling symlinks
rm -f %{buildroot}%{_modulesdir}/source \
      %{buildroot}%{_modulesdir}/build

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

ln -sfv "%{_usrsrc}/linux-headers-%{uname_r}" "%{buildroot}%{_modulesdir}/build"

find %{buildroot}/lib/modules -name '*.ko' -print0 | xargs -0 chmod u+x

%ifarch aarch64
ARCH_FLAGS="EXTRA_CFLAGS=-Wno-error=format-overflow"
%endif

%make_build -C tools ARCH=%{arch} DESTDIR=%{buildroot} \
     prefix=%{_prefix} $ARCH_FLAGS \
     PYTHON=python3 \
     perf_install

%make_build -C tools/perf ARCH=%{arch} DESTDIR=%{buildroot} \
     prefix=%{_prefix} PYTHON=python3 \
     install-python_ext

%ifarch x86_64
%make_build -C tools ARCH=%{arch} DESTDIR=%{buildroot} \
      prefix=%{_prefix} mandir=%{_mandir} \
      PYTHON=python3 \
      turbostat_install cpupower_install
%endif

%make_install %{?_smp_mflags} -C tools/bpf prefix=%{_prefix}

mkdir -p %{buildroot}%{_modulesdir}/dracut.conf.d/
cp -p %{SOURCE19} %{buildroot}%{_modulesdir}/dracut.conf.d/%{name}.conf

%include %{SOURCE2}
%include %{SOURCE6}
%include %{SOURCE18}

%post
/sbin/depmod -a %{uname_r}
ln -sf linux-%{uname_r}.cfg /boot/photon.cfg

%post drivers-gpu
/sbin/depmod -a %{uname_r}

%post drivers-sound
/sbin/depmod -a %{uname_r}

%files
%defattr(-,root,root)
/boot/System.map-%{uname_r}
/boot/config-%{uname_r}
/boot/vmlinuz-%{uname_r}
%config(noreplace) /boot/linux-%{uname_r}.cfg
%defattr(0644,root,root)
%{_modulesdir}/*
%exclude %{_modulesdir}/build
%exclude %{_modulesdir}/kernel/drivers/gpu
%exclude %{_modulesdir}/kernel/sound
%exclude %{_includedir}/powercap.h
%ifarch aarch64
%exclude %{_modulesdir}/kernel/drivers/staging/vc04_services/bcm2835-audio
%endif

%config(noreplace) %{_modulesdir}/dracut.conf.d/%{name}.conf

%files docs
%defattr(-,root,root)
%{_docdir}/linux-%{uname_r}/*
%ifarch x86_64
%{_mandir}/*
%endif

%files devel
%defattr(-,root,root)
%{_modulesdir}/build
%{_usrsrc}/linux-headers-%{uname_r}

%files drivers-gpu
%defattr(-,root,root)
%{_modulesdir}/kernel/drivers/gpu

%files drivers-sound
%defattr(-,root,root)
%{_modulesdir}/kernel/sound
%ifarch aarch64
%{_modulesdir}/kernel/drivers/staging/vc04_services/bcm2835-audio
%endif

%files tools
%defattr(-,root,root)
%ifarch aarch64
%exclude %{_libdir}/traceevent
%endif
%{_bindir}/*
# exclude bpf_jit_disasm due to binutils-libs dependency
# 91, 92 differ in binutils version
%exclude %{_bindir}/bpf_jit_disasm
%{_sysconfdir}/bash_completion.d/perf
%{_libexecdir}/perf-core
%{_datadir}/perf-core
%{_docdir}/perf-tip
%{_includedir}/perf/*
%ifarch x86_64
%{_includedir}/cpufreq.h
%{_includedir}/cpuidle.h
%{_libdir}/libcpupower.so*
%{_docdir}/packages/cpupower
%{_datadir}/bash-completion/completions/cpupower
%config(noreplace) %{_sysconfdir}/cpufreq-bench.conf
%{_sbindir}/cpufreq-bench
%{_datadir}/locale/*/LC_MESSAGES/cpupower.mo
%endif

%files python3-perf
%defattr(-,root,root)
%{python3_sitelib}/*

%files -n bpftool
%defattr(-,root,root)
%{_sbindir}/bpftool
%{_datadir}/bash-completion/completions/bpftool

%if 0%{?canister_build}
%files fips-canister
%defattr(-,root,root)
%{_libdir}/fips-canister/*
%endif

%changelog
* Thu Dec 31 2026 Daniel Casota <dcasota@gmail.com> 6.12.123-7
- Share canister_config.inc; build the canister against the current kernel
* Wed Dec 30 2026 Guruswamy Basavaiah <guruswamy.basavaiah@broadcom.com> 6.12.123-6
- Fixes CVE-2026-74314
* Thu Dec 24 2026 Ankit Jain <ankit-aj.jain@broadcom.com> 6.12.123-5
- Fixes CVE-2026-98815
* Wed Dec 23 2026 Gerrit Photon <svc.photon-ci@broadcom.com> 6.12.123-4
- Fixes CVE-2026-98341
* Wed Dec 23 2026 Ankit Jain <ankit-aj.jain@broadcom.com> 6.12.123-3
- Fixes CVE-2026-98800
* Tue Dec 22 2026 Keerthana K <keerthana.kalyanasundaram@broadcom.com> 6.12.123-2
- Fixes CVE-2026-98747
* Sun Dec 20 2026 Gerrit Photon <svc.photon-ci@broadcom.com> 6.12.123-1
- Update to version 6.12.123
* Fri Dec 18 2026 Srinidhi Rao <srinidhi.rao@broadcom.com> 6.12.122-4
- Fixes CVE-2026-52953
* Fri Dec 18 2026 Ajay Kaher <ajay.kaher@broadcom.com> 6.12.122-3
- Fixes CVE-2026-139120
* Thu Dec 17 2026 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 6.12.122-2
- Fix aarch64 build
* Wed Dec 16 2026 Gerrit Photon <svc.photon-ci@broadcom.com> 6.12.122-1
- Update to version 6.12.122
* Wed Dec 16 2026 Brennan Lamoreaux <brennan.lamoreaux@broadcom.com> 6.12.121-5
- Fixes CVE-2026-98814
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
* Fri Nov 20 2026 Keerthana K <keerthana.kalyanasundaram@broadcom.com> 6.12.116-5
- Fixes CVE-2026-92500
* Tue Nov 17 2026 Ankit Jain <ankit-aj.jain@broadcom.com> 6.12.116-4
- Upgrade efa/ena to 3.4.1/2.17.4 version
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
* Thu Oct 22 2026 Brennan Lamoreaux <brennan.lamoreaux@broadcom.com> 6.12.113-3
- Drop 0003-of-overlay-Correct-symbol-path-fixups.patch, superseded by upstream 21c89ff1fc86
* Thu Oct 22 2026 Shivani Agarwal <shivani.agarwal@broadcom.com> 6.12.113-2
- Fixes CVE-2026-72345, CVE-2026-89682, CVE-2026-90149, CVE-2026-90217, CVE-2026-90231, CVE-2026-90240, CVE-2026-90343, CVE-2026-92499, CVE-2026-93221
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
* Wed Sep 23 2026 Keerthana K <keerthana.kalyanasundaram@broadcom.com> 6.12.109-9
- Fixes CVE-2026-46325, CVE-2026-68242, CVE-2026-68258
* Mon Sep 21 2026 Brennan Lamoreaux <brennan.lamoreaux@broadcom.com> 6.12.109-8
- Fixes CVE-2026-68426
* Mon Sep 21 2026 Shivani Agarwal <shivani.agarwal@broadcom.com> 6.12.109-7
- Fixes CVE-2026-64388, CVE-2026-72031, CVE-2026-72341, CVE-2026-72439
* Fri Sep 18 2026 Guruswamy Basavaiah <guruswamy.basavaiah@broadcom.com> 6.12.109-6
- Fixes CVE-2026-68337, CVE-2026-68441
* Thu Sep 17 2026 srinidhira0 <srinidhi.rao@broadcom.com> 6.12.109-5
- Fixes CVE-2026-43464, CVE-2026-45932, CVE-2026-46324, CVE-2026-52956
* Wed Sep 16 2026 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 6.12.109-4
- Fix rpm build warnings
- Exclude bpf_jit_disasm binary to avoid binutils-libs dependency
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
* Mon Aug 31 2026 Shivani Agarwal <shivani.agarwal@broadcom.com> 6.12.103-11
- Rebased acvp patches for linux-6.12.10*
* Mon Aug 31 2026 Keerthana K <keerthana.kalyanasundaram@broadcom.com> 6.12.103-10
- Fix CVE-2026-68082
* Tue Aug 25 2026 Ajay Kaher <ajay.kaher@broadcom.com> 6.12.103-9
- Fixes CVEs
* Tue Aug 25 2026 Guruswamy Basavaiah <guruswamy.basavaiah@broadcom.com> 6.12.103-8
- Fixes CVE-2026-63979, CVE-2026-64024, CVE-2026-64066, CVE-2026-64067, CVE-2026-64068
* Fri Aug 21 2026 Srinidhi Rao <srinidhi.rao@broadcom.com> 6.12.103-7
- Make ima module to use lib sha1 instead of crypto shash
* Thu Aug 20 2026 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 6.12.103-6
- Remove linux requires from linux-tools
- Users are expected to handle that part if there is a mismatch between tools and kernel
* Wed Aug 19 2026 Vamsi Krishna Brahmajosyula <vamsi-krishna.brahmajosyula@broadcom.com> 6.12.103-5
- Remove selinux=0 from default cmdline; SELinux is now disabled via selinux-policy
* Mon Aug 17 2026 Keerthana K <keerthana.kalyanasundaram@broadcom.com> 6.12.103-4
- rap_plugin: fix function alignment gap and tighten caller-side check to match KCFI
- Update canister v6.12.60-18.2 with rap_plugin function alignment gap fix
* Sat Aug 15 2026 Vamsi Krishna Brahmajosyula <vamsi-krishna.brahmajosyula@broadcom.com> 6.12.103-3
- Extend to build for 91 and above
* Thu Aug 13 2026 srinidhira0 <srinidhi.rao@broadcom.com> 6.12.103-2
- Fixes CVE-2026-52988, CVE-2026-52991, CVE-2026-53089, CVE-2026-53091
* Mon Aug 10 2026 Gerrit Photon <svc.photon-ci@broadcom.com> 6.12.103-1
- Update to version 6.12.103
* Thu Aug 06 2026 Vamsi Krishna Brahmajosyula <vamsi-krishna.brahmajosyula@broadcom.com> 6.12.96-9
- Make SELinux opt-in by default (add selinux=0 to default cmdline)
* Thu Aug 06 2026 Shivani Agarwal <shivani.agarwal@broadcom.com> 6.12.96-8
- Rebased acvp patches for linux-6.12.9*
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
* Mon Jun 22 2026 Gerrit Photon <svc.photon-ci@broadcom.com> 6.12.94-1
- Update to version 6.12.94
* Sat Jun 20 2026 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 6.12.92-3
- Add mpc-devel to build requires
* Thu Jun 04 2026 Ankit Jain <ankit-aj.jain@broadcom.com> 6.12.92-2
- Consolidate CVE patches into kernel_cve_patches.inc (range 3000-3999)
* Tue Jun 02 2026 Shivani Agarwal <shivani.agarwal@broadcom.com> 6.12.92-1
- Update to version 6.12.92
- Fix CVE-2025-68359 and CVE-2026-43101
- sshedi: fix vmlinux exclusion issue from debuginfo rpm
* Tue May 19 2026 Brennan Lamoreaux <brennan.lamoreaux@broadcom.com> 6.12.87-2
- Fix CVE-2026-43083
* Mon May 11 2026 Brennan Lamoreaux <brennan.lamoreaux@broadcom.com> 6.12.87-1
- Update to version 6.12.87
* Tue May 05 2026 Ankit Jain <ankit-aj.jain@broadcom.com> 6.12.78-5
- Moved SPECS/linux/v6.12(common branch) to SPECS/linux(5.0 branch)
- Used merge commit to keep the history in 5.0 itself
* Mon Apr 27 2026 Ajay Kaher <ajay.kaher@broadcom.com> 6.12.78-4
- Disable CONFIG_PER_VMA_LOCK
* Fri Apr 10 2026 Keerthana K <keerthana.kalyanasundaram@broadcom.com> 6.12.78-3
- Drop unused HCX patches
* Sun Apr 05 2026 Vamsi Krishna Brahmajosyula <vamsi-krishna.brahmajosyula@broadcom.com> 6.12.78-2
- Fix linux-tools build with newer glibc
* Thu Mar 26 2026 Keerthana K <keerthana.kalyanasundaram@broadcom.com> 6.12.78-1
- Update to version 6.12.78
* Mon Mar 16 2026 Alexey Makhalov <alexey.makhalov@broadcom.com> 6.12.69-7
- SELinux as a default LSM
- Add erofs support
- Enable CONFIG_NF_FLOW_TABLE=m
* Mon Mar 09 2026 Keerthana K <keerthana.kalyanasundaram@broadcom.com> 6.12.69-6
- Fix af_unix boolean registration from the wrong array to the correct one
* Wed Mar 04 2026 Keerthana K <keerthana.kalyanasundaram@broadcom.com> 6.12.69-5
- HCX: Update enums to higher value to avoid UAPI conflict with new kernel features
* Mon Mar 02 2026 Shivani Agarwal <shivani.agarwal@broadcom.com> 6.12.69-4
- Fix aarch64 build
* Thu Feb 26 2026 Bo Gan <bo.gan@broadcom.com> 6.12.69-3
- Enable MEMCG_V1 and CPUSETS_V1 for other flavors as generic/x86 does
* Fri Feb 20 2026 Alexey Makhalov <alexey.makhalov@broadcom.com> 6.12.69-2
- Support steal clock on TDX enabled VMs
* Fri Feb 20 2026 Shivani Agarwal <shivani.agarwal@broadcom.com> 6.12.69-1
- Update to version 6.12.69
* Wed Feb 18 2026 Guruswamy Basavaiah <guruswamy.basavaiah@broadcom.com> 6.12.60-22
- Disable Bluetooth and CAN support
- Fix requires on doc sub package
* Wed Feb 11 2026 Brennan Lamoreaux <brennan.lamoreaux@broadcom.com> 6.12.60-21
- Port ARM patches to v6.12 and include new patch for reporting guest crashes
- the VMware hypervisor
* Tue Feb 10 2026 Guruswamy Basavaiah <guruswamy.basavaiah@broadcom.com> 6.12.60-20
- HCX patches ported to 6.12 kernel
* Fri Feb 06 2026 Keerthana K <keerthana.kalyanasundaram@broadcom.com> 6.12.60-19
- Update canister version to 6.12.60-18
* Thu Feb 05 2026 Brennan Lamoreaux <brennan.lamoreaux@broadcom.com> 6.12.60-18
- Improve FIPS canister matching plugin
* Tue Feb 03 2026 Ankit Jain <ankit-aj.jain@broadcom.com> 6.12.60-17
- Add viomem kernel module
* Tue Feb 03 2026 Brennan Lamoreaux <brennan.lamoreaux@broadcom.com> 6.12.60-16
- Track internal/external requests to jitterentropy
* Mon Feb 02 2026 Srinidhi Rao <srinidhi.rao@broadcom.com> 6.12.60-15
- Enable CONFIG_TDX_GUEST_DRIVER required for CoCo.
* Thu Jan 22 2026 Keerthana K <keerthana.kalyanasundaram@broadcom.com> 6.12.60-14
- Update canister version to 6.12.60-13
* Thu Jan 15 2026 Alexey Makhalov <alexey.makhalov@broadcom.com> 6.12.60-13
- .config: added security hardened changes.
- canister_build: official build of the canister to include previous fix.
* Mon Jan 12 2026 Keerthana K <keerthana.kalyanasundaram@broadcom.com> 6.12.60-12
- canister_build: Fix UAF (req->iv) in seqiv
* Wed Jan 07 2026 Keerthana K <keerthana.kalyanasundaram@broadcom.com> 6.12.60-11
- Update jitterentropy driver names in canister_algs list
* Sat Jan 03 2026 Guruswamy Basavaiah <guruswamy.basavaiah@broadcom.com> 6.12.60-10
- Introduce /sys/kernel/vmgenid
* Fri Jan 02 2026 Guruswamy Basavaiah <guruswamy.basavaiah@broadcom.com> 6.12.60-9
- Enable CONFIG_NFT_FIB_IPV4 and CONFIG_NFT_FIB_IPV6
* Mon Dec 29 2025 Guruswamy Basavaiah <guruswamy.basavaiah@broadcom.com> 6.12.60-8
- Disable CONFIG_GCC_PLUGIN_LATENT_ENTROPY
* Mon Dec 22 2025 Kuntal Nayak <kuntal.nayak@broadcom.com> 6.12.60-7
- Fix SBAT validation order
* Fri Dec 19 2025 Guruswamy Basavaiah <guruswamy.basavaiah@broadcom.com> 6.12.60-6
- Disable unique naming for *.ko.debug to make crash utility happy
* Fri Dec 12 2025 Kuntal Nayak <kuntal.nayak@broadcom.com> 6.12.60-5
- Inject photon KM certificate to trusted keyring
* Fri Dec 12 2025 Ankit Jain <ankit-aj.jain@broadcom.com> 6.12.60-4
- Consuming canister.
* Thu Dec 11 2025 Ankit Jain <ankit-aj.jain@broadcom.com> 6.12.60-3
- Remove module.h and other related metadata from aes/sha256.c
* Thu Dec 04 2025 Guruswamy Basavaiah <guruswamy.basavaiah@broadcom.com> 6.12.60-2
- Enable CONFIG_ARM64_ERRATUM_3194386
* Thu Dec 04 2025 Srinidhi Rao <srinidhi.rao@broadcom.com> 6.12.60-1
- Update to version 6.12.60.
* Wed Dec 03 2025 Ankit Jain <ankit-aj.jain@broadcom.com> 6.12.57-9
- canister: Move out lib/crypto/{mpi/memneq/utils/gf128mul} of boundry
* Mon Dec 01 2025 Guruswamy Basavaiah <guruswamy.basavaiah@broadcom.com> 6.12.57-8
- Enable CONFIG_GVE for gVNIC support
* Mon Dec 01 2025 Srinidhi Rao <srinidhi.rao@broadcom.com> 6.12.57-7
- Add VAES based alsos to canister approved list.
* Tue Nov 25 2025 Shivani Agarwal <shivani.agarwal@broadcom.com> 6.12.57-6
- Add kat_build flag for CMVP demo, Remove patch for allow external IVs for ACVP
* Tue Nov 25 2025 Guruswamy Basavaiah <guruswamy.basavaiah@broadcom.com> 6.12.57-5
- Keep .BTF section in kernel modules
* Mon Nov 24 2025 Ankit Jain <ankit-aj.jain@broadcom.com> 6.12.57-4
- Revert: canister: adding asn1_decoder library
* Fri Nov 14 2025 Brennan Lamoreaux <brennan.lamoreaux@broadcom.com> 6.12.57-3
- Add jitterentropy_rng_proxy
* Thu Nov 13 2025 Ankit Jain <ankit-aj.jain@broadcom.com> 6.12.57-2
- Make lib/digsig to use lib SHA1 instead of crypto shash API
* Tue Nov 11 2025 Srinidhi Rao <srinidhi.rao@broadcom.com> 6.12.57-1
- Update to version 6.12.57
* Tue Nov 11 2025 Ankit Jain <ankit-aj.jain@broadcom.com> 6.12.41-24
- Removed '__SCT__cond_resched' symbol from canister
* Thu Nov 06 2025 Srinidhi Rao <srinidhi.rao@broadcom.com> 6.12.41-23
- Introduce new printk wrapper for FIPS canister.
* Thu Oct 30 2025 Ankit Jain <ankit-aj.jain@broadcom.com> 6.12.41-22
- Moving rfc4543 of gcm out of canister boundry.
- Removed all approved/non-approved log indicators.
* Mon Oct 27 2025 Alexey Makhalov <alexey.makhalov@broadcom.com> 6.12.41-21
- Consume a canister binary via RPM dependency
* Fri Oct 24 2025 Guruswamy Basavaiah <guruswamy.basavaiah@broadcom.com> 6.12.41-20
- perf: add patch to collect off-cpu sample
* Mon Oct 13 2025 Ankit Jain <ankit-aj.jain@broadcom.com> 6.12.41-19
- Moving asn1-decoder API into canister boundry.
- Restore rsa-pkcs1pad encrypt/decrypt in rsa-pkcs1pad.c, disallow in fips mode
- Make sha1 combinations as fips_allowed=0 for self-test
* Mon Oct 06 2025 Alexey Makhalov <alexey.makhalov@broadcom.com> 6.12.41-18
- Canister: use __NO_FORTIFY and use memcpy as is
* Tue Sep 30 2025 Alexey Makhalov <alexey.makhalov@broadcom.com> 6.12.41-17
- Cleanup canister usage/build patch sets
* Tue Sep 30 2025 Alexey Makhalov <alexey.makhalov@broadcom.com> 6.12.41-16
- fips-canister: go back to tarball as the only way to preserve unstripped
  fips_canister.o
* Mon Sep 29 2025 Ankit Jain <ankit-aj.jain@broadcom.com> 6.12.41-15
- Moving MPI library API inside canister
* Mon Sep 29 2025 Shivani Agarwal <shivani.agarwal@broadcom.com> 6.12.41-14
- crypto: zero initialize memory allocated via sock_kmalloc
* Fri Sep 26 2025 Alexey Makhalov <alexey.makhalov@broadcom.com> 6.12.41-13
- fips-canister: prepare for RPM consumption instead of a tarball
* Fri Sep 26 2025 Alexey Makhalov <alexey.makhalov@broadcom.com> 6.12.41-12
- Canister: Perform partial relocation for local symbols
* Mon Sep 22 2025 Brennan Lamoreaux <brennan.lamoreaux@broadcom.com> 6.12.41-11
- Totally block external IVs for gcm(aes)
* Thu Sep 18 2025 Ajay Kaher <ajay.kaher@broadcom.com> 6.12.41-10
- Fixes for vmwnet3 driver
* Wed Sep 17 2025 Alexey Makhalov <alexey.makhalov@broadcom.com> 6.12.41-9
- Canister: Move crypto_inc to lib/crypto/utils.c
* Wed Sep 17 2025 Alexey Makhalov <alexey.makhalov@broadcom.com> 6.12.41-8
- Canister: Move shasum helpers to the canister
* Thu Sep 11 2025 Srinidhi Rao <srinidhi.rao@broadcom.com> 6.12.41-7
- Select jitterentropy mem size as 32KB
- Disable jent_loop_shuffle in Jitterentropy.
- Add support for OSR(max) calculation.
* Thu Sep 11 2025 Alexey Makhalov <alexey.makhalov@broadcom.com> 6.12.41-6
- Canister: Add ghasg accelerator and lib/crypto utils
- Canister: fix shasum accelerators inclusion
- Canister: creation and integrity ehnancements
* Wed Sep 10 2025 Alexey Makhalov <alexey.makhalov@broadcom.com> 6.12.41-5
- Canister: introduce straight-line-speculation mitigation
* Mon Sep 08 2025 Shivani Agarwal <shivani.agarwal@broadcom.com> 6.12.41-4
- Resolve random EBUSY status for RSA signature verification test
* Mon Aug 25 2025 Shivani Agarwal <shivani.agarwal@broadcom.com> 6.12.41-3
- Removed rsa, cfb(aes) and added ecdsa-nist-p521 to tamper alg_list,
- Added HMAC and HASH DRBGs using SHA-384 in FIPS mode
* Thu Aug 21 2025 Alexey Makhalov <alexey.makhalov@broadcom.com> 6.12.41-2
- Add shasums accelerators
- Speedup algos registration in non-FIPS mode
* Thu Aug 14 2025 Srinidhi Rao <srinidhi.rao@broadcom.com> 6.12.41-1
- Update to version 6.12.41
* Tue Aug 5 2025 Brennan Lamoreaux <brennan.lamoreaux@broadcom.com> 6.12.34-9
- Convert ACVP printk to pr_debug
* Mon Jul 28 2025 Brennan Lamoreaux <brennan.lamoreaux@broadcom.com> 6.12.34-8
- Convert canister structure spinlock fields to static memory
* Thu Jul 24 2025 Alexey Makhalov <alexey.makhalov@broadcom.com> 6.12.34-7
- Fix KAT build
- Spec clean up around fips macros
* Fri Jul 18 2025 Srinidhi Rao <srinidhi.rao@broadcom.com> 6.12.34-6
- Add sample collection support for Jitterentropy.
* Wed Jul 16 2025 Brennan Lamoreaux <brenna.lamoreaux@broadcom.com> 6.12.34-5
- Implement structure member type check within GCC plugins. Obsoletes
- old structure comparator test.
* Tue Jul 15 2025 Vamsi Krishna Brahmajosyula <vamsi-krishna.brahmajosyula@broadcom.com> 6.12.34-4
- linux: Use canister 6.12.34-3
* Fri Jul 11 2025 Vamsi Krishna Brahmajosyula <vamsi-krishna.brahmajosyula@broadcom.com> 6.12.34-3
- Pending ECB move changes
* Thu Jul 03 2025 Alexey Makhalov <alexey.makhalov@broadcom.com> 6.12.34-2
- Move ecb out of canister
- Clean up and reorder SREL type & addon combinations
- Add readline-devel as a build requirement for tools
* Fri Jun 27 2025 Srinidhi Rao <srinidhi.rao@broadcom.com> 6.12.34-1
- Upgrade linux kernel to version 6.12.34.
* Wed Jun 25 2025 Vamsi Krishna Brahmajosyula <vamsi-krishna.brahmajosyula@broadcom.com> 6.12.1-19
- linux: Use canister version 6.12.1-18.ph5
* Tue Jun 17 2025 Vamsi Krishna Brahmajosyula <vamsi-krishna.brahmajosyula@broadcom.com> 6.12.1-18
- Move sha1 functions out of canister boundry
- Do not register sha1 to crypt api when fips is enabled
* Fri Jun 13 2025 Brennan Lamoreaux <brennan.lamoreaux@broadcom.com> 6.12.1-17
- Introduce FIPS canister plugins
* Tue Jun 03 2025 Srinidhi Rao <srinidhi.rao@broadcom.com> 6.12.1-16
- Changes to Jitterentropy.
* Thu May 15 2025 Ankit Jain <ankit-aj.jain@broadcom.com> 6.12.1-15
- Moved 'x86_cpu_id' struct access to fips canister wrapper
- Disable alloc_hook_tags if MEM_PROFILING is disabled
* Sat May 10 2025 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 6.12.1-14
- Require coreutils and remove xml-security-c-devel from build requires
* Wed Apr 30 2025 Vamsi Krishna Brahmajosyula <vamsi-krishna.brahmajosyula@broadcom.com> 6.12.1-13
- Move rsa-pkcs1pad encrypt/decrypt functions out of canister boundry
- Fail rsa-pkcs1pad encrypt/decrypt in fips mode
- Use version-release for canister version, remove 6.0.0
* Tue Apr 22 2025 Shivani Agarwal <shivani.agarwal@broadcom.com> 6.12.1-12
- Update canister binary v6.12.1-11
* Thu Apr 17 2025 Shivani Agarwal <shivani.agarwal@broadcom.com> 6.12.1-11
- Remove essIV and echainIV from canister
* Tue Mar 25 2025 Ankit Jain <ankit-aj.jain@broadcom.com> 6.12.1-10
- Sign kernel module using SHA3-512 hash algo
* Thu Mar 20 2025 Kuntal Nayak <kuntal.nayak@broadcom.com> 6.12.1-9
- Include SBAT and kexec patches
* Wed Mar 19 2025 Shivani Agarwal <shivani.agarwal@broadcom.com> 6.12.1-8
- Enable hmac(sha384) self-test
* Thu Mar 13 2025 Mukul Sikka <mukul.sikka@broadcom.com> 6.12.1-7
- Release bump for SRP compliance
* Mon Mar 03 2025 Shivani Agarwal <shivani.agarwal@broadcom.com> 6.12.1-6
- Fix build error in acvp build and some spec refinement
* Mon Feb 24 2025 Keerthana K <keerthana.kalyanasundaram@broadcom.com> 6.12.1-5
- Update fips canister to version 6.0.0-6.12.1-4
- Improve fips canister struct definition check
* Mon Feb 24 2025 Keerthana K <keerthana.kalyanasundaram@broadcom.com> 6.12.1-4
- Add Support for essiv echainiv in canister
* Mon Feb 24 2025 Keerthana K <keerthana.kalyanasundaram@broadcom.com> 6.12.1-3
- Canister build for v6.12.x
* Thu Feb 20 2025 Srinidhi Rao <srinidhi.rao@broadcom.com> 6.12.1-2
- Enable cgroup_v1 support for mem & cpuset control groups.
* Tue Feb 04 2025 Srinidhi Rao <srinidhi.rao@broadcom.com> 6.12.1-1
- Upgrade to version 6.12.x.
* Thu Sep 12 2024 Ajay Kaher <ajay.kaher@broadcom.com> 6.6.28-2
- Fix backward compatibility issue
* Thu Aug 29 2024 Srinidhi Rao <srinidhi.rao@broadcom.com> 6.6.28-1
- Upgrade to version 6.6.x.
* Fri May 17 2024 Srish Srinivasan <srish.srinivasan@broadcom.com> 6.1.83-6
- Re-enable CONFIG_SECURITY_SELINUX_DEVELOP to fix boot time regressions
  in stig hardened systems.
* Fri May 17 2024 Srish Srinivasan <srish.srinivasan@broadcom.com> 6.1.83-5
- linux-generic will now obsolete and provide linux-secure as linux-secure
  has been merged into linux-generic. This will ensure tdnf update on
  Photon 5.0 is handled gracefully.
* Mon Apr 29 2024 Roye Eshed <roye.eshed@broadcom.com> 6.1.83-4
- Fix for CVE-2023-52586 by disabling CONFIG_DRM_MSM
* Mon Apr 29 2024 Vamsi Krishna Brahmajosyula <vamsi-krishna.brahmajosyula@broadcom.com> 6.1.83-3
- Enable CONFIG_ATA_PIIX for ata/pata intel SFF drivers replacing legacy IDE drivers
* Mon Apr 29 2024 Kuntal Nayak <kuntal.nayak@broadcom.com> 6.1.83-2
- Patched CVE-2024-26643
* Mon Apr 29 2024 Keerthana K <keerthana.kalyanasundaram@broadcom.com> 6.1.83-1
- Update to version 6.1.83
- Fix CVE-2024-26642
* Mon Apr 29 2024 Kuntal Nayak <kuntal.nayak@broadcom.com> 6.1.81-5
- Update SBAT verification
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
* Mon Apr 29 2024 Srish Srinivasan <ssrish@vmware.com> 6.1.62-13
- print kernel crypto API return status for LKCM5 demo
- move all the ACVP related patches under a dedicated directory called
  acvp_patches
* Mon Apr 22 2024 Keerthana K <keerthana.kalyanasundaram@broadcom.com> 6.1.62-12
- Port secure kernel changes to generic
* Tue Mar 26 2024 Ashwin Dayanand Kamat <ashwin.kamat@broadcom.com> 6.1.62-11
- Fix proc_sched_rt01 ltp testcase failure
* Mon Feb 12 2024 Srish Srinivasan <srish.srinivasan@broadcom.com> 6.1.62-10
- Update canister version to 5.0.0-6.1.75-2
* Fri Feb 02 2024 Shivani Agarwal <shivani.agarwal@broadcom.com> 6.1.62-9
- Enable CONFIG_PROC_EVENTS
* Wed Dec 20 2023 Keerthana K <keerthanak@vmware.com> 6.1.62-8
- Update canister to 5.0.0-6.1.62-13
* Wed Dec 20 2023 Keerthana K <keerthanak@vmware.com> 6.1.62-7
- FIPS: Add log messages for approved and non-approved services
- Remove fips=2 logic
* Wed Dec 20 2023 Keerthana K <keerthanak@vmware.com> 6.1.62-6
- Added self-tests for rsa-pkcs1pad in combination with sha1, sha224, sha384 and sha512
* Wed Dec 20 2023 Keerthana K <keerthanak@vmware.com> 6.1.62-5
- Update canister to 5.0.0-6.1.62-7
* Wed Dec 20 2023 Keerthana K <keerthanak@vmware.com> 6.1.62-4
- Update canister to 5.0.0-6.1.62-2
* Wed Dec 20 2023 Vamsi Krishna Brahmajosyula <vbrahmajosyula@vmware.com> 6.1.62-3
- Fix RSA self tests
* Wed Nov 29 2023 Brennan Lamoreaux <blamoreaux@vmware.com> 6.1.62-2
- Fix for CVE-2023-2176
* Wed Nov 29 2023 Ankit Jain <ankitja@vmware.com> 6.1.62-1
- Update to version 6.1.62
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
- Introduce SBAT verificaion in addition to signature on kexec
* Wed Nov 29 2023 Srish Srinivasan <ssrish@vmware.com> 6.1.56-8
- Upgrade canister to 5.0.0-6.1.56-6
* Wed Nov 29 2023 Srish Srinivasan <ssrish@vmware.com> 6.1.56-7
- Added cts to crypto self-tests
- Removed rsa(pkcs1pad, sha256), rsa(pkcs1pad, sha512),
  cbc, and ctr from crypto self-tests
- Added ECC pubkey generation and verification success messages
* Wed Nov 29 2023 Keerthana K <keerthanak@vmware.com> 6.1.56-6
- Modified ecdh-nist-p384 vector to generate ECC keypair
* Wed Nov 29 2023 Vamsi Krishna Brahmajosyula <vbrahmajosyula@vmware.com> 6.1.56-5
- Upgrade canister to 5.0.0-6.1.56-3
* Wed Nov 29 2023 Srish Srinivasan <ssrish@vmware.com> 6.1.56-4
- Adding support for ACVP build
- Added jitterentropy implementation of SHA3-256
* Wed Nov 29 2023 Srish Srinivasan <ssrish@vmware.com> 6.1.56-3
- Add missing self-test vector for ecdh-nist-p384 with genkey
* Wed Nov 29 2023 Srinidhi Rao <srinidhir@vmware.com> 6.1.56-2
- Jitterentropy wrapper changes.
* Wed Nov 29 2023 Vamsi Krishna Brahmajosyula <vbrahmajosyula@vmware.com> 6.1.56-1
- Upgrade to 6.1.56
* Wed Nov 29 2023 Vamsi Krishna Brahmajosyula <vbrahmajosyula@vmware.com> 6.1.53-6
- Fix for CVE-2023-42754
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
* Wed Nov 22 2023 Srish Srinivasan <ssrish@vmware.com> 6.1.41-4
- Enable CONFIG_DEBUG_INFO_BTF=y
* Wed Nov 22 2023 Kuntal Nayak <nkuntal@vmware.com> 6.1.41-3
- Enable Kconfig CONFIG_KEXEC_FILE for kexec signature verify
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
* Mon Jul 17 2023 Keerthana K <keerthanak@vmware.com> 6.1.10-15
- Use canister version 5.0.0-6.1.37-2
* Tue Jul 11 2023 Shreenidhi Shedi <sshedi@vmware.com> 6.1.10-14
- Bump version as a part of elfutils upgrade
* Fri Apr 28 2023 Shreenidhi Shedi <sshedi@vmware.com> 6.1.10-13
- Remove dracut & initramfs from requires
* Wed Apr 26 2023 Shreenidhi Shedi <sshedi@vmware.com> 6.1.10-12
- Remove rpi fan driver patch
* Wed Apr 05 2023 Ajay Kaher <akaher@vmware.com> 6.1.10-11
- perf: remove libunwind dependency
* Fri Mar 31 2023 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 6.1.10-10
- Expose Photon kernel macros to simplify building out-of-tree drivers.
* Thu Mar 30 2023 Brennan Lamoreaux <blamoreaux@vmware.com> 6.1.10-9
- Update drivers
- iavf: 4.8.2
- ice: 1.11.14
- i40e: 2.22.18
* Sun Mar 26 2023 Vamsi Krishna Brahmajosyula <vbrahmajosyula@vmware.com> 6.1.10-8
- Use canister version 5.0.0-6.1.10-8
* Tue Mar 21 2023 Shreenidhi Shedi <sshedi@vmware.com> 6.1.10-7
- Fix initramfs trigger
* Thu Mar 16 2023 Keerthana K <keerthanak@vmware.com> 6.1.10-6
- Enable FIPS canister binary usage
* Tue Mar 07 2023 Him Kalyan Bordoloi <bordoloih@vmware.com> 6.1.10-5
- Add ENA and EFA drivers to ARM build
* Tue Mar 07 2023 Shreenidhi Shedi <sshedi@vmware.com> 6.1.10-4
- Fix initrd driver list for aarch64
* Thu Mar 02 2023 Shreenidhi Shedi <sshedi@vmware.com> 6.1.10-3
- Fix initrd generation logic
- Add dracut, initramfs to requires
* Fri Feb 24 2023 Ankit Jain <ankitja@vmware.com> 6.1.10-2
- Exclude iavf.conf
* Wed Feb 22 2023 Bo Gan <ganb@vmware.com> 6.1.10-1
- Update to 6.1.10
* Tue Feb 21 2023 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 6.0.7-11
- Enable turbostat to work in the guest on VMware hypervisor.
* Tue Feb 21 2023 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 6.0.7-10
- Update i40e driver to v2.19.3 to prevent kernel warnings
* Mon Feb 20 2023 Ajay Kaher <akaher@vmware.com> 6.0.7-9
- exclude man dir from linux-tools
* Thu Feb 02 2023 Shreenidhi Shedi <sshedi@vmware.com> 6.0.7-8
- Fix requires
* Wed Jan 25 2023 Ashwin Dayanand Kamat <kashwindayan@vmware.com> 6.0.7-7
- Enable CONFIG_PCI_PF_STUB
* Tue Jan 17 2023 Him Kalyan Bordoloi <bordoloih@vmware.com> 6.0.7-6
- Depricate linux-aws kernel flavor
* Fri Jan 13 2023 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 6.0.7-5
- Fix IRQ affinities of i40e, iavf and ice drivers
* Mon Jan 09 2023 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 6.0.7-4
- Update Intel drivers i40e to v2.16.11, iavf to v4.5.3 and ice to v1.9.11
* Fri Jan 06 2023 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 6.0.7-3
- Port patch to allow disabling PCI resets from vfio_pci driver to 6.0
- Move the module parameter disable_resets from vfio_pci to
- vfio_pci_core module, to make it work with kernel 6.0.
* Fri Jan 06 2023 Vamsi Krishna Brahmajosyula <vbrahmajosyula@vmware.com> 6.0.7-2
- Bump up due to change in elfutils
* Tue Dec 20 2022 Bo Gan <ganb@vmware.com> 6.0.7-1
- Update to 6.0.7
- Enable PREEMPT_DYNAMIC
- Enable extra Dell platform drivers.
- Enable security configs, RANDOMIZE_KSTACK_OFFSET and others.
- Change from SLAB to SLUB
- aarch64/config: match x86 on non-arch specific setting.
- aarch64/config: don't set CAVIUM_ERRATUM_23154 and wait for ESX support
* Mon Dec 19 2022 Dweep Advani <dadvani@vmware.com> 5.10.142-5
- Ignore warnings to keep building tools
* Mon Oct 31 2022 Prashant S Chauhan <psinghchauha@vmware.com> 5.10.142-4
- Dont throw error for supported deprecated modules of py311
* Thu Oct 20 2022 Vamsi Krishna Brahmajosyula <vbrahmajosyula@vmware.com> 5.10.142-3
- Fix build with latest toolchain
* Wed Sep 28 2022 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 5.10.142-2
- Replace rpm macro 'name' with 'linux' to be consistent with other flavors.
* Wed Sep 28 2022 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 5.10.142-1
- Update to version 5.10.142
* Tue Sep 27 2022 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 5.10.132-1
- Update to version 5.10.132
* Tue Sep 27 2022 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 5.10.118-10
- Backport fixes for CVE-2022-0500
* Tue Sep 27 2022 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 5.10.118-9
- Fix for CVE-2022-2585, CVE-2022-2586 and CVE-2022-2588
* Tue Sep 27 2022 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 5.10.118-8
- Update iavf driver to v4.4.2
- Update ice driver to v1.8.3
* Mon Sep 26 2022 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 5.10.118-7
- .config: enable CONFIG_NET_ACT_SIMP
* Mon Sep 26 2022 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 5.10.118-6
- .config: enable CONFIG_X86_CPU_RESCTRL
* Fri Sep 23 2022 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 5.10.118-5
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
* Tue Sep 20 2022 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 5.10.103-4
- Fix for CVE-2022-1016
* Tue Sep 20 2022 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 5.10.103-3
- Fix SEV and Hypercall alternative inst. patches
* Tue Sep 20 2022 Shreenidhi Shedi <sshedi@vmware.com> 5.10.103-2
- Add bpftool subpackage
* Thu Sep 15 2022 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 5.10.103-1
- Update to version 5.10.103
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
* Wed Sep 14 2022 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 5.10.83-5
- Fix CVE-2021-4155 and CVE-2021-4204
* Wed Sep 14 2022 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 5.10.83-4
- Enable crypto related configs in aarch64 similar to x86_64
- crypto_self_test and broken kattest module enhancements
* Tue Sep 13 2022 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 5.10.83-3
- mm: fix percpu allocation for memoryless nodes
- pvscsi: fix disk detection issue
* Tue Sep 13 2022 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 5.10.83-2
- remove tmem, lvm in add-drivers list
- lvm drivers are built as part of dm-mod
- tmem module no longer exists
* Mon Sep 12 2022 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 5.10.83-1
- Update to version 5.10.83
* Mon Sep 12 2022 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 5.10.78-14
- .config: Enable eBPF net packet filtering support.
* Mon Aug 08 2022 Shreenidhi Shedi <sshedi@vmware.com> 5.10.78-13
- Scriptlets fixes and improvements
* Wed Jul 20 2022 Tejaswini Jayaramaiah <jtejaswini@vmware.com> 5.10.78-12
- Enable CONFIG_CGROUP_BPF in config to run containers with cgroup v2
* Wed Jul 13 2022 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 5.10.78-11
- Add PCI quirk to allow multiple devices under the same virtual
- PCI bridge to be put into separate IOMMU groups.
* Tue Jul 12 2022 Sharan Turlapati <sturlpati@vmware.com> 5.10.78-10
- Allow PCI resets to be disabled from vfio_pci
* Wed Jun 29 2022 Keerthana K <keerthanak@vmware.com> 5.10.78-9
- Reduce FIPS canister memory footprint by disabling CONFIG_KALLSYMS_ALL
- Add only fips_canister-kallsyms to vmlinux instead of all symbols
* Fri Jun 24 2022 Shreenidhi Shedi <sshedi@vmware.com> 5.10.78-8
- Fix debug_package macro usage while adding vmlinux to debuginfo rpm
* Tue Jun 14 2022 Brennan Lamoreaux <blamoreaux@vmware.com> 5.10.78-7
- Enable CONFIG_LIVEPATCH, which requires enabling ftrace, and related.
* Tue Apr 05 2022 Shreenidhi Shedi <sshedi@vmware.com> 5.10.78-6
- Enable CONFIG_EXT2_FS_XATTR & related parameters
* Tue Jan 25 2022 Alexey Makhalov <amakhalov@vmware.com> 5.10.78-5
- .config: enable squashfs module, enable crypto user api rng.
* Thu Nov 25 2021 Ashwin Dayanand Kamat <kashwindayan@vmware.com> 5.10.78-4
- Disable md5 algorithm for sctp if fips is enabled.
* Fri Nov 19 2021 Keerthana K <keerthanak@vmware.com> 5.10.78-3
- Add arm64 hypervisor detection and kmsg dumper
* Thu Nov 11 2021 Satya Naga Vasamsetty <svasamsetty@vmware.com> 5.10.78-2
- compile with openssl 3.0.0
* Mon Nov 08 2021 Vikash Bansal <bvikas@vmware.com> 5.10.78-1
- Update to version 5.10.78
* Thu Oct 28 2021 Sharan Turlapati <sturlapati@vmware.com> 5.10.75-1
- Update to version 5.10.75
* Thu Sep 09 2021 Alexey Makhalov <amakhalov@vmware.com> 5.10.61-2
- .config enable CONFIG_MOUSE_PS2_VMMOUSE and CONFIG_INPUT_UINPUT
- Enable sta by default
* Fri Aug 27 2021 Ankit Jain <ankitja@vmware.com> 5.10.61-1
- Update to version 5.10.61
* Wed Aug 18 2021 Keerthana K <keerthanak@vmware.com> 5.10.52-2
- Update ice driver to v1.6.4
- Update i40e driver to v2.15.9
- Update iavf driver to v4.2.7
* Fri Jul 23 2021 Him Kalyan Bordoloi <bordoloih@vmware.com> 5.10.52-1
- Update to version 5.10.52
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
- Remove XR usb driver support
- .config: Enable CONFIG_FANOTIFY_ACCESS_PERMISSIONS
* Wed Jun 02 2021 Keerthana K <keerthanak@vmware.com> 5.10.35-4
- Fix for CVE-2021-3573
* Thu May 20 2021 Ajay Kaher <akaher@vmware.com> 5.10.35-3
- Add Rpi fan driver
* Thu May 20 2021 Ajay Kaher <akaher@vmware.com> 5.10.35-2
- Fix for CVE-2021-3564
* Mon May 17 2021 Ajay Kaher <akaher@vmware.com> 5.10.35-1
- Update to version 5.10.35
* Thu May 13 2021 Sharan Turlapati <sturlapati@vmware.com> 5.10.25-10
- Fix for CVE-2021-23133
* Tue May 11 2021 Ankit Jain <ankitja@vmware.com> 5.10.25-9
- .config: Enable MLX5_INFINIBAND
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
- Remove hmac(sha224) test from broken kat test.
* Mon Apr 19 2021 Sharan Turlapati <sturlapati@vmware.com> 5.10.25-3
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
* Mon Mar 01 2021 Alexey Makhalov <amakhalov@vmware.com> 5.10.4-17
- FIPS canister update
* Fri Feb 19 2021 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 5.10.4-16
- Fix /boot/photon.cfg symlink when /boot is a separate partition.
* Fri Feb 19 2021 Ajay Kaher <akaher@vmware.com> 5.10.4-15
- Added SEV-ES improvement patches
* Thu Feb 18 2021 Ajay Kaher <akaher@vmware.com> 5.10.4-14
- Enable CONFIG_WDAT_WDT
* Thu Feb 18 2021 Ajay Kaher <akaher@vmware.com> 5.10.4-13
- lower the loglevel for floppy driver
* Thu Feb 18 2021 Sharan Turlapati <sturlapati@vmware.com> 5.10.4-12
- Enable CONFIG_IFB
* Wed Feb 17 2021 Ankit Jain <ankitja@vmware.com> 5.10.4-11
- Added latest out of tree version of Intel ice driver
* Tue Feb 16 2021 Alexey Makhalov <amakhalov@vmware.com> 5.10.4-10
- Fix perf compilation issue with gcc-10.2.0 for aarch64
* Mon Feb 15 2021 Keerthana K <keerthanak@vmware.com> 5.10.4-9
- Added crypto_self_test and kattest module.
- These patches are applied when kat_build is enabled.
* Wed Feb 03 2021 Him Kalyan Bordoloi <bordoloih@vmware.com> 5.10.4-8
- Update i40e driver to v2.13.10
- Add out of tree iavf driver
- Enable CONFIG_NET_TEAM
* Thu Jan 28 2021 Alexey Makhalov <amakhalov@vmware.com> 5.10.4-7
- Use secure FIPS canister.
* Mon Jan 25 2021 Ankit Jain <ankitja@vmware.com> 5.10.4-6
- Enabled CONFIG_WIREGUARD
* Fri Jan 22 2021 Keerthana K <keerthanak@vmware.com> 5.10.4-5
- Build kernel with FIPS canister.
* Wed Jan 20 2021 Alexey Makhalov <amakhalov@vmware.com> 5.10.4-4
- Handle module.lds for aarch64 in the same way as for x86_64
* Wed Jan 13 2021 Sharan Turlapati <sturlapati@vmware.com> 5.10.4-3
- Remove traceevent/plugins from linux-tools
* Mon Jan 11 2021 Bo Gan <ganb@vmware.com> 5.10.4-2
- Fix aarch64 build failure
* Mon Jan 04 2021 Bo Gan <ganb@vmware.com> 5.10.4-1
- Update to 5.10.4
- Drop out-of-tree SEV-ES functional patches (already upstreamed).
* Wed Dec 09 2020 Ajay Kaher <akaher@vmware.com> 5.9.0-9
- To dynamic load Overlays adding of_configfs patches v5.9.y.
* Tue Dec 01 2020 Prashant S Chauhan <psinghchauha@vmware.com> 5.9.0-8
- Added ami for arm support in linux generic, added multiple drivers
- in aarch64 to support aws ami
* Thu Nov 12 2020 Ajay Kaher <akaher@vmware.com> 5.9.0-7
- .config: support for floppy disk and ch341 usb to serial
* Wed Nov 11 2020 Tapas Kundu <tkundu@vmware.com> 5.9.0-6
- Fix perf python script for compatibility with python 3.9
* Tue Nov 10 2020 Keerthana K <keerthanak@vmware.com> 5.9.0-5
- Fix CVE-2020-8694
* Fri Nov 06 2020 Keerthana K <keerthanak@vmware.com> 5.9.0-4
- Fix CVE-2020-25704
* Tue Nov 03 2020 Srinidhi Rao <srinidhir@vmware.com> 5.9.0-3
- Remove the support of fipsify and hmacgen
* Tue Oct 27 2020 Piyush Gupta <gpiyush@vmware.com> 5.9.0-2
- Fix aarch64 build failure due to missing CONFIG_FB_ARMLCD
* Mon Oct 19 2020 Bo Gan <ganb@vmware.com> 5.9.0-1
- Update to 5.9.0
* Wed Sep 30 2020 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 5.9.0-rc7.1
- Update to version 5.9.0-rc7
* Mon Sep 21 2020 Bo Gan <ganb@vmware.com> 5.9.0-rc4.1
- Update to 5.9.0-rc4
- AMD SEV-ES Support
- RPI4 Support
- config_common: Reduce linked-in modules
- Drop NXP LS10XXa board support
* Tue Sep 08 2020 Satya Naga Vasamsetty <svasamsetty@vmware.com> 4.19.127-6
- Fix build failure with binutils updated to 2.35
* Wed Aug 05 2020 Sharan Turlapati <sturlapati@vmware.com> 4.19.127-5
- Enable CONFIG_TCP_CONG_BBR
* Wed Jul 29 2020 Alexey Makhalov <amakhalov@vmware.com> 4.19.127-4
- .config: add zram module
* Mon Jul 27 2020 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 4.19.127-3
- Fix CVE-2020-14331
* Fri Jul 17 2020 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 4.19.127-2
- Fix aarch64 build failure due to missing i40e man pages.
* Tue Jun 23 2020 Keerthana K <keerthanak@vmware.com> 4.19.127-1
- Update to version 4.19.127
* Tue Jun 16 2020 Him Kalyan Bordoloi <bordoloih@vmware.com> 4.19.112-14
- Add latest out of tree version of i40e driver
* Wed Jun 10 2020 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 4.19.112-13
- Enable CONFIG_VFIO_NOIOMMU
* Tue Jun 09 2020 Alexey Makhalov <amakhalov@vmware.com> 4.19.112-12
- Add intel_sgx module (-drivers-intel-sgx subpackage)
* Fri Jun 05 2020 Ankit Jain <ankitja@vmware.com> 4.19.112-11
- Enabled CONFIG_BINFMT_MISC
* Tue Jun 02 2020 Vikash Bansal <bvikas@vmware.com> 4.19.112-10
- Add patch to fix CVE-2019-18885
* Mon Jun 1 2020 Shreenidhi Shedi <sshedi@vmware.com> 4.19.112-9
- Keep modules of running kernel till next boot
* Sat May 30 2020 Alexey Makhalov <amakhalov@vmware.com> 4.19.112-8
- .config: add gs_usb module
* Wed May 20 2020 Tapas Kundu <tkundu@vmware.com> 4.19.112-7
- Added linux-python3-perf subpackage.
- Added turbostat and cpupower to tools for x86_64.
- linux-python3-perf replaces python3-perf.
* Fri May 15 2020 Him Kalyan Bordoloi <bordoloih@vmware.com> 4.19.112-6
- Add uio_pic_generic driver support in config
* Wed May 06 2020 Siddharth Chandrasekaran <csiddharth@vmware.com> 4.19.112-5
- Add patch to fix CVE-2020-10711
* Wed Apr 29 2020 Keerthana K <keerthanak@vmware.com> 4.19.112-4
- Photon-checksum-generator version update to 1.1.
* Wed Apr 29 2020 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 4.19.112-3
- Enable additional config options.
* Wed Apr 15 2020 Vikash Bansal <bvikas@vmware.com> 4.19.112-2
- HMAC-SHA256 digest of hmac_generator module moved to hmacgen package
* Wed Apr 08 2020 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 4.19.112-1
- Update to version 4.19.112
* Tue Mar 31 2020 Vikash Bansal <bvikas@vmware.com> 4.19.104-2
- hmac generation of crypto modules and initrd generation changes if fips=1
* Wed Mar 25 2020 Vikash Bansal <bvikas@vmware.com> 4.19.104-1
- Update to version 4.19.104
* Mon Mar 23 2020 Alexey Makhalov <amakhalov@vmware.com> 4.19.97-8
- Fix perf compilation issue with binutils >= 2.34.
* Mon Mar 16 2020 Keerthana K <keerthanak@vmware.com> 4.19.97-7
- Adding Enhances depedency to hmacgen.
* Wed Mar 04 2020 Vikash Bansal <bvikas@vmware.com> 4.19.97-6
- Backporting of patch continuous testing of RNG from urandom
* Tue Feb 25 2020 Ajay Kaher <akaher@vmware.com> 4.19.97-5
- Fix CVE-2019-16234
* Tue Feb 11 2020 Keerthana K <keerthanak@vmware.com> 4.19.97-4
- Add photon-checksum-generator source tarball and remove hmacgen patch.
- Exclude hmacgen.ko from base package.
* Fri Jan 31 2020 Ajay Kaher <akaher@vmware.com> 4.19.97-3
- Move snd-bcm2835.ko to linux-drivers-sound rpm
* Wed Jan 29 2020 Keerthana K <keerthanak@vmware.com> 4.19.97-2
- Update tcrypt to test drbg_pr_sha256 and drbg_nopr_sha256.
- Update testmgr to add drbg_pr_ctr_aes256 test vectors.
* Fri Jan 17 2020 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 4.19.97-1
- Update to version 4.19.97
* Thu Jan 16 2020 Srinidhi Rao <srinidhir@vmware.com> 4.19.87-6
- Enable DRBG HASH and DRBG CTR support.
* Wed Jan 08 2020 Ajay Kaher <akaher@vmware.com> 4.19.87-5
- Enabled configs RTC_DRV_PL030, RTC_DRV_PL031
* Fri Jan 03 2020 Keerthana K <keerthanak@vmware.com> 4.19.87-4
- Modify tcrypt to remove tests for algorithms that are not supported in photon.
- Added tests for DH, DRBG algorithms.
* Thu Jan 02 2020 Keerthana K <keerthanak@vmware.com> 4.19.87-3
- Update fips Kat tests patch.
* Mon Dec 09 2019 Alexey Makhalov <amakhalov@vmware.com> 4.19.87-2
- Cross compilation support
* Fri Dec 06 2019 Ajay Kaher <akaher@vmware.com> 4.19.87-1
- Update to version 4.19.87
* Tue Dec 03 2019 Keerthana K <keerthanak@vmware.com> 4.19.84-4
- Adding hmac sha256/sha512 generator kernel module for fips.
* Tue Nov 26 2019 Ajay Kaher <akaher@vmware.com> 4.19.84-3
- Fix CVE-2019-19062, CVE-2019-19066, CVE-2019-19072,
- CVE-2019-19073, CVE-2019-19074, CVE-2019-19078
* Mon Nov 18 2019 Alexey Makhalov <amakhalov@vmware.com> 4.19.84-2
- .config: infiniband support.
* Tue Nov 12 2019 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 4.19.84-1
- Update to version 4.19.84
- Fix CVE-2019-18814
* Fri Nov 08 2019 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 4.19.82-1
- Update to version 4.19.82
* Thu Nov 07 2019 Jorgen Hansen (VMware) <jhansen@vmware.com> 4.19.79-3
- Fix vsock QP detach with outgoing data
* Thu Oct 24 2019 Ajay Kaher <akaher@vmware.com> 4.19.79-2
- Enabled WiFi and BT config for Dell 5K.
* Tue Oct 15 2019 Ajay Kaher <akaher@vmware.com> 4.19.79-1
- Update to version 4.19.79
- Fix CVE-2019-17133
* Mon Oct 14 2019 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 4.19.76-5
- Add megaraid_sas driver to initramfs
* Mon Oct 14 2019 Bo Gan <ganb@vmware.com> 4.19.76-4
- Enable IMA with SHA256 as default hash algorithm
* Thu Oct 10 2019 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 4.19.76-3
- Add additional BuildRequires and Requires to fix issues with perf, related to
- interactive UI and C++ symbol demangling. Also update the last few perf python
- scripts in Linux kernel to use python3 syntax.
* Thu Oct 10 2019 Harinadh D <hdommaraju@vmware.com> 4.19.76-2
- Adding lvm and dm-mod modules to support root as lvm
* Wed Oct 02 2019 Ajay Kaher <akaher@vmware.com> 4.19.76-1
- Update to version 4.19.76
- Enable USB_SERIAL_PL2303 for aarch64
* Mon Sep 30 2019 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 4.19.72-1
- Update to version 4.19.72
* Thu Sep 05 2019 Alexey Makhalov <amakhalov@vmware.com> 4.19.69-3
- Avoid oldconfig which leads to potential build hang
- Fix archdir usage
* Thu Sep 05 2019 Ajay Kaher <akaher@vmware.com> 4.19.69-2
- Adding SPI and Audio interfaces in rpi3 device tree
- Adding spi0 and audio overlays
- Copying rpi dt in /boot/broadcom as u-boot picks from here
* Fri Aug 30 2019 Alexey Makhalov <amakhalov@vmware.com> 4.19.69-1
- Update to version 4.19.69
* Fri Aug 23 2019 Alexey Makhalov <amakhalov@vmware.com> 4.19.65-4
- NXP ls1046a frwy board support.
- config_aarch64: add fsl_dpaa2 support.
- fix fsl_dpaa_mac initialization issue.
* Wed Aug 14 2019 Raejoon Jung <rjung@vmware.com> 4.19.65-3
- Backport of Secure Boot UEFI certificate import from v5.2
* Mon Aug 12 2019 Ajay Kaher <akaher@vmware.com> 4.19.65-2
- Fix config_aarch64 for v4.19.65
* Tue Aug 06 2019 Alexey Makhalov <amakhalov@vmware.com> 4.19.65-1
- Update to version 4.19.65
- Fix CVE-2019-1125 (SWAPGS)
* Tue Jul 30 2019 Ajay Kaher <akaher@vmware.com> 4.19.52-7
- Added of_configfs patches to dynamic load Overlays.
* Thu Jul 25 2019 Keerthana K <keerthanak@vmware.com> 4.19.52-6
- Fix postun scriplet.
* Thu Jul 11 2019 Keerthana K <keerthanak@vmware.com> 4.19.52-5
- Enable kernel configs necessary for BPF Compiler Collection (BCC).
* Wed Jul 10 2019 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 4.19.52-4
- Deprecate linux-aws-tools in favor of linux-tools.
* Tue Jul 02 2019 Alexey Makhalov <amakhalov@vmware.com> 4.19.52-3
- Fix 9p vsock 16bit port issue.
* Thu Jun 20 2019 Tapas Kundu <tkundu@vmware.com> 4.19.52-2
- Enabled CONFIG_I2C_CHARDEV to support lm-sensors
* Mon Jun 17 2019 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 4.19.52-1
- Update to version 4.19.52
- Fix CVE-2019-12456, CVE-2019-12379, CVE-2019-12380, CVE-2019-12381,
- CVE-2019-12382, CVE-2019-12378, CVE-2019-12455
* Tue May 28 2019 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 4.19.40-3
- Change default I/O scheduler to 'deadline' to fix performance issue.
* Tue May 14 2019 Keerthana K <keerthanak@vmware.com> 4.19.40-2
- Fix to parse through /boot folder and update symlink (/boot/photon.cfg) if
- mulitple kernels are installed and current linux kernel is removed.
* Tue May 07 2019 Ajay Kaher <akaher@vmware.com> 4.19.40-1
- Update to version 4.19.40
* Thu Apr 11 2019 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 4.19.32-3
- Update config_aarch64 to fix ARM64 build.
* Fri Mar 29 2019 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 4.19.32-2
- Fix CVE-2019-10125
* Wed Mar 27 2019 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 4.19.32-1
- Update to version 4.19.32
* Thu Mar 14 2019 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 4.19.29-1
- Update to version 4.19.29
* Tue Mar 05 2019 Ajay Kaher <akaher@vmware.com> 4.19.26-1
- Update to version 4.19.26
* Thu Feb 21 2019 Him Kalyan Bordoloi <bordoloih@vmware.com> 4.19.15-3
- Fix CVE-2019-8912
* Thu Jan 24 2019 Alexey Makhalov <amakhalov@vmware.com> 4.19.15-2
- Add WiFi (ath10k), sensors (i2c,spi), usb support for NXP LS1012A board.
* Tue Jan 15 2019 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 4.19.15-1
- Update to version 4.19.15
* Fri Jan 11 2019 Srinidhi Rao <srinidhir@vmware.com> 4.19.6-7
- Add Network support for NXP LS1012A board.
* Wed Jan 09 2019 Ankit Jain <ankitja@vmware.com> 4.19.6-6
- Enable following for x86_64 and aarch64:
-  Enable Kernel Address Space Layout Randomization.
-  Enable CONFIG_SECURITY_NETWORK_XFRM
* Fri Jan 04 2019 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 4.19.6-5
- Enable AppArmor by default.
* Wed Jan 02 2019 Alexey Makhalov <amakhalov@vmware.com> 4.19.6-4
- .config: added Compulab fitlet2 device drivers
- .config_aarch64: added gpio sysfs support
- renamed -sound to -drivers-sound
* Tue Jan 01 2019 Ajay Kaher <akaher@vmware.com> 4.19.6-3
- .config: Enable CONFIG_PCI_HYPERV driver
* Wed Dec 19 2018 Srinidhi Rao <srinidhir@vmware.com> 4.19.6-2
- Add NXP LS1012A support.
* Mon Dec 10 2018 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 4.19.6-1
- Update to version 4.19.6
* Fri Dec 07 2018 Alexey Makhalov <amakhalov@vmware.com> 4.19.1-3
- .config: added qmi wwan module
* Mon Nov 12 2018 Ajay Kaher <akaher@vmware.com> 4.19.1-2
- Fix config_aarch64 for 4.19.1
* Mon Nov 05 2018 Srivatsa S. Bhat (VMware) <srivatsa@csail.mit.edu> 4.19.1-1
- Update to version 4.19.1
* Tue Oct 16 2018 Him Kalyan Bordoloi <bordoloih@vmware.com> 4.18.9-5
- Change in config to enable drivers for zigbee and GPS
* Fri Oct 12 2018 Ajay Kaher <akaher@vmware.com> 4.18.9-4
- Enable LAN78xx for aarch64 rpi3
* Fri Oct 5 2018 Ajay Kaher <akaher@vmware.com> 4.18.9-3
- Fix config_aarch64 for 4.18.9
- Add module.lds for aarch64
* Wed Oct 03 2018 Srivatsa S. Bhat <srivatsa@csail.mit.edu> 4.18.9-2
- Use updated steal time accounting patch.
- .config: Enable CONFIG_CPU_ISOLATION and a few networking options
- that got accidentally dropped in the last update.
* Mon Oct 1 2018 Srivatsa S. Bhat <srivatsa@csail.mit.edu> 4.18.9-1
- Update to version 4.18.9
* Tue Sep 25 2018 Ajay Kaher <akaher@vmware.com> 4.14.67-2
- Build hang (at make oldconfig) fix in config_aarch64
* Wed Sep 19 2018 Srivatsa S. Bhat <srivatsa@csail.mit.edu> 4.14.67-1
- Update to version 4.14.67
* Tue Sep 18 2018 Srivatsa S. Bhat <srivatsa@csail.mit.edu> 4.14.54-7
- Add rdrand-based RNG driver to enhance kernel entropy.
* Sun Sep 02 2018 Srivatsa S. Bhat <srivatsa@csail.mit.edu> 4.14.54-6
- Add full retpoline support by building with retpoline-enabled gcc.
* Thu Aug 30 2018 Srivatsa S. Bhat <srivatsa@csail.mit.edu> 4.14.54-5
- Apply out-of-tree patches needed for AppArmor.
* Wed Aug 22 2018 Alexey Makhalov <amakhalov@vmware.com> 4.14.54-4
- Fix overflow kernel panic in rsi driver.
- .config: enable BT stack, enable GPIO sysfs.
- Add Exar USB serial driver.
* Fri Aug 17 2018 Ajay Kaher <akaher@vmware.com> 4.14.54-3
- Enabled USB PCI in config_aarch64
- Build hang (at make oldconfig) fix in config_aarch64
* Thu Jul 19 2018 Alexey Makhalov <amakhalov@vmware.com> 4.14.54-2
- .config: usb_serial_pl2303=m,wlan=y,can=m,gpio=y,pinctrl=y,iio=m
* Mon Jul 09 2018 Him Kalyan Bordoloi <bordoloih@vmware.com> 4.14.54-1
- Update to version 4.14.54
* Fri Jan 26 2018 Alexey Makhalov <amakhalov@vmware.com> 4.14.8-2
- Added vchiq entry to rpi3 dts
- Added dtb-rpi3 subpackage
* Fri Dec 22 2017 Alexey Makhalov <amakhalov@vmware.com> 4.14.8-1
- Version update
* Wed Dec 13 2017 Alexey Makhalov <amakhalov@vmware.com> 4.9.66-4
- KAT build support
* Thu Dec 07 2017 Alexey Makhalov <amakhalov@vmware.com> 4.9.66-3
- Aarch64 support
* Tue Dec 05 2017 Alexey Makhalov <amakhalov@vmware.com> 4.9.66-2
- Sign and compress modules after stripping. fips=1 requires signed modules
* Mon Dec 04 2017 Srivatsa S. Bhat <srivatsa@csail.mit.edu> 4.9.66-1
- Version update
* Tue Nov 21 2017 Srivatsa S. Bhat <srivatsa@csail.mit.edu> 4.9.64-1
- Version update
* Mon Nov 06 2017 Srivatsa S. Bhat <srivatsa@csail.mit.edu> 4.9.60-1
- Version update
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
* Tue Aug 22 2017 Anish Swaminathan <anishs@vmware.com> 4.9.43-2
- Add missing xen block drivers
* Mon Aug 14 2017 Alexey Makhalov <amakhalov@vmware.com> 4.9.43-1
- Version update
- [feature] new sysctl option unprivileged_userns_clone
* Wed Aug 09 2017 Alexey Makhalov <amakhalov@vmware.com> 4.9.41-2
- Fix CVE-2017-7542
- [bugfix] Added ccm,gcm,ghash,lzo crypto modules to avoid
    panic on modprobe tcrypt
* Mon Aug 07 2017 Alexey Makhalov <amakhalov@vmware.com> 4.9.41-1
- Version update
* Fri Aug 04 2017 Bo Gan <ganb@vmware.com> 4.9.38-6
- Fix initramfs triggers
* Tue Aug 01 2017 Anish Swaminathan <anishs@vmware.com> 4.9.38-5
- Allow some algorithms in FIPS mode
- Reverts 284a0f6e87b0721e1be8bca419893902d9cf577a and backports
- bcf741cb779283081db47853264cc94854e7ad83 in the kernel tree
- Enable additional NF features
* Fri Jul 21 2017 Anish Swaminathan <anishs@vmware.com> 4.9.38-4
- Add patches in Hyperv codebase
* Fri Jul 21 2017 Anish Swaminathan <anishs@vmware.com> 4.9.38-3
- Add missing hyperv drivers
* Thu Jul 20 2017 Alexey Makhalov <amakhalov@vmware.com> 4.9.38-2
- Disable scheduler beef up patch
* Tue Jul 18 2017 Alexey Makhalov <amakhalov@vmware.com> 4.9.38-1
- Fix CVE-2017-11176 and CVE-2017-10911
* Mon Jul 03 2017 Xiaolin Li <xiaolinl@vmware.com> 4.9.34-3
- Add libdnet-devel, kmod-devel and libmspack-devel to BuildRequires
* Thu Jun 29 2017 Divya Thaluru <dthaluru@vmware.com> 4.9.34-2
- Added obsolete for deprecated linux-dev package
* Wed Jun 28 2017 Alexey Makhalov <amakhalov@vmware.com> 4.9.34-1
- [feature] 9P FS security support
- [feature] DM Delay target support
- Fix CVE-2017-1000364 ("stack clash") and CVE-2017-9605
* Thu Jun 8 2017 Alexey Makhalov <amakhalov@vmware.com> 4.9.31-1
- Fix CVE-2017-8890, CVE-2017-9074, CVE-2017-9075, CVE-2017-9076
    CVE-2017-9077 and CVE-2017-9242
- [feature] IPV6 netfilter NAT table support
* Fri May 26 2017 Alexey Makhalov <amakhalov@vmware.com> 4.9.30-1
- Added ENA driver for AMI
- Fix CVE-2017-7487 and CVE-2017-9059
* Wed May 17 2017 Vinay Kulkarni <kulkarniv@vmware.com> 4.9.28-2
- Enable IPVLAN module.
* Tue May 16 2017 Alexey Makhalov <amakhalov@vmware.com> 4.9.28-1
- Version update
* Wed May 10 2017 Alexey Makhalov <amakhalov@vmware.com> 4.9.27-1
- Version update
* Sun May 7 2017 Alexey Makhalov <amakhalov@vmware.com> 4.9.26-1
- Version update
- Removed version suffix from config file name
* Thu Apr 27 2017 Bo Gan <ganb@vmware.com> 4.9.24-2
- Support dynamic initrd generation
* Tue Apr 25 2017 Alexey Makhalov <amakhalov@vmware.com> 4.9.24-1
- Fix CVE-2017-6874 and CVE-2017-7618.
- Fix audit-devel BuildRequires.
- .config: build nvme and nvme-core in kernel.
* Mon Mar 6 2017 Alexey Makhalov <amakhalov@vmware.com> 4.9.13-2
- .config: NSX requirements for crypto and netfilter
* Tue Feb 28 2017 Alexey Makhalov <amakhalov@vmware.com> 4.9.13-1
- Update to linux-4.9.13 to fix CVE-2017-5986 and CVE-2017-6074
* Thu Feb 09 2017 Alexey Makhalov <amakhalov@vmware.com> 4.9.9-1
- Update to linux-4.9.9 to fix CVE-2016-10153, CVE-2017-5546,
    CVE-2017-5547, CVE-2017-5548 and CVE-2017-5576.
- .config: added CRYPTO_FIPS support.
* Tue Jan 10 2017 Alexey Makhalov <amakhalov@vmware.com> 4.9.2-1
- Update to linux-4.9.2 to fix CVE-2016-10088
- Move linux-tools.spec to linux.spec as -tools subpackage
* Mon Dec 19 2016 Xiaolin Li <xiaolinl@vmware.com> 4.9.0-2
- BuildRequires Linux-PAM-devel
* Mon Dec 12 2016 Alexey Makhalov <amakhalov@vmware.com> 4.9.0-1
- Update to linux-4.9.0
- Add paravirt stolen time accounting feature (from linux-esx),
    but disable it by default (no-vmw-sta cmdline parameter)
* Thu Dec  8 2016 Alexey Makhalov <amakhalov@vmware.com> 4.4.35-3
- net-packet-fix-race-condition-in-packet_set_ring.patch
    to fix CVE-2016-8655
* Wed Nov 30 2016 Alexey Makhalov <amakhalov@vmware.com> 4.4.35-2
- Expand `uname -r` with release number
- Check for build-id matching
- Added syscalls tracing support
- Compress modules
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
- .config: add cgrup_hugetlb support
- .config: add netfilter_xt_{set,target_ct} support
- .config: add netfilter_xt_match_{cgroup,ipvs} support
* Thu Nov 10 2016 Alexey Makhalov <amakhalov@vmware.com> 4.4.31-1
- Update to linux-4.4.31
* Fri Oct 21 2016 Alexey Makhalov <amakhalov@vmware.com> 4.4.26-1
- Update to linux-4.4.26
* Wed Oct 19 2016 Alexey Makhalov <amakhalov@vmware.com> 4.4.20-6
- net-add-recursion-limit-to-GRO.patch
- scsi-arcmsr-buffer-overflow-in-arcmsr_iop_message_xfer.patch
* Tue Oct 18 2016 Alexey Makhalov <amakhalov@vmware.com> 4.4.20-5
- ipip-properly-mark-ipip-GRO-packets-as-encapsulated.patch
- tunnels-dont-apply-GRO-to-multiple-layers-of-encapsulation.patch
* Mon Oct  3 2016 Alexey Makhalov <amakhalov@vmware.com> 4.4.20-4
- Package vmlinux with PROGBITS sections in -debuginfo subpackage
* Tue Sep 27 2016 Alexey Makhalov <amakhalov@vmware.com> 4.4.20-3
- .config: CONFIG_IP_SET_HASH_{IPMARK,MAC}=m
* Tue Sep 20 2016 Alexey Makhalov <amakhalov@vmware.com> 4.4.20-2
- Add -release number for /boot/* files
- Use initrd.img with version and release number
- Rename -dev subpackage to -devel
* Wed Sep  7 2016 Alexey Makhalov <amakhalov@vmware.com> 4.4.20-1
- Update to linux-4.4.20
- apparmor-fix-oops-validate-buffer-size-in-apparmor_setprocattr.patch
- keys-fix-asn.1-indefinite-length-object-parsing.patch
* Thu Aug 25 2016 Alexey Makhalov <amakhalov@vmware.com> 4.4.8-11
- vmxnet3 patches to bumpup a version to 1.4.8.0
* Wed Aug 10 2016 Alexey Makhalov <amakhalov@vmware.com> 4.4.8-10
- Added VSOCK-Detach-QP-check-should-filter-out-non-matching-QPs.patch
- .config: pmem hotplug + ACPI NFIT support
- .config: enable EXPERT mode, disable UID16 syscalls
* Thu Jul 07 2016 Alexey Makhalov <amakhalov@vmware.com> 4.4.8-9
- .config: pmem + fs_dax support
* Fri Jun 17 2016 Alexey Makhalov <amakhalov@vmware.com> 4.4.8-8
- patch: e1000e-prevent-div-by-zero-if-TIMINCA-is-zero.patch
- .config: disable rt group scheduling - not supported by systemd
* Wed Jun 15 2016 Harish Udaiya Kumar <hudaiyakumar@vmware.com> 4.4.8-7
- fixed the capitalization for - System.map
* Thu May 26 2016 Alexey Makhalov <amakhalov@vmware.com> 4.4.8-6
- patch: REVERT-sched-fair-Beef-up-wake_wide.patch
* Tue May 24 2016 Priyesh Padmavilasom <ppadmavilasom@vmware.com> 4.4.8-5
- GA - Bump release of all rpms
* Mon May 23 2016 Harish Udaiya Kumar <hudaiyakumar@vmware.com> 4.4.8-4
- Fixed generation of debug symbols for kernel modules & vmlinux.
* Mon May 23 2016 Divya Thaluru <dthaluru@vmware.com> 4.4.8-3
- Added patches to fix CVE-2016-3134, CVE-2016-3135
* Wed May 18 2016 Harish Udaiya Kumar <hudaiyakumar@vmware.com> 4.4.8-2
- Enabled CONFIG_UPROBES in config as needed by ktap
* Wed May 04 2016 Alexey Makhalov <amakhalov@vmware.com> 4.4.8-1
- Update to linux-4.4.8
- Added net-Drivers-Vmxnet3-set-... patch
* Tue May 03 2016 Vinay Kulkarni <kulkarniv@vmware.com> 4.2.0-27
- Compile Intel GigE and VMXNET3 as part of kernel.
* Thu Apr 28 2016 Nick Shi <nshi@vmware.com> 4.2.0-26
- Compile cramfs.ko to allow mounting cramfs image
* Tue Apr 12 2016 Vinay Kulkarni <kulkarniv@vmware.com> 4.2.0-25
- Revert network interface renaming disable in kernel.
* Tue Mar 29 2016 Alexey Makhalov <amakhalov@vmware.com> 4.2.0-24
- Support kmsg dumping to vmware.log on panic
- sunrpc: xs_bind uses ip_local_reserved_ports
* Mon Mar 28 2016 Harish Udaiya Kumar <hudaiyakumar@vmware.com> 4.2.0-23
- Enabled Regular stack protection in Linux kernel in config
* Thu Mar 17 2016 Harish Udaiya Kumar <hudaiyakumar@vmware.com> 4.2.0-22
- Restrict the permissions of the /boot/System.map-X file
* Fri Mar 04 2016 Alexey Makhalov <amakhalov@vmware.com> 4.2.0-21
- Patch: SUNRPC: Do not reuse srcport for TIME_WAIT socket.
* Wed Mar 02 2016 Alexey Makhalov <amakhalov@vmware.com> 4.2.0-20
- Patch: SUNRPC: Ensure that we wait for connections to complete
    before retrying
* Fri Feb 26 2016 Alexey Makhalov <amakhalov@vmware.com> 4.2.0-19
- Disable watchdog under VMware hypervisor.
* Thu Feb 25 2016 Alexey Makhalov <amakhalov@vmware.com> 4.2.0-18
- Added rpcsec_gss_krb5 and nfs_fscache
* Mon Feb 22 2016 Alexey Makhalov <amakhalov@vmware.com> 4.2.0-17
- Added sysctl param to control weighted_cpuload() behavior
* Thu Feb 18 2016 Divya Thaluru <dthaluru@vmware.com> 4.2.0-16
- Disabling network renaming
* Sun Feb 14 2016 Alexey Makhalov <amakhalov@vmware.com> 4.2.0-15
- veth patch: don’t modify ip_summed
* Thu Feb 11 2016 Alexey Makhalov <amakhalov@vmware.com> 4.2.0-14
- Full tickless -> idle tickless + simple CPU time accounting
- SLUB -> SLAB
- Disable NUMA balancing
- Disable stack protector
- No build_forced no-CBs CPUs
- Disable Expert configuration mode
- Disable most of debug features from 'Kernel hacking'
* Mon Feb 08 2016 Alexey Makhalov <amakhalov@vmware.com> 4.2.0-13
- Double tcp_mem limits, patch is added.
* Wed Feb 03 2016 Anish Swaminathan <anishs@vmware.com>  4.2.0-12
- Fixes for CVE-2015-7990/6937 and CVE-2015-8660.
* Tue Jan 26 2016 Anish Swaminathan <anishs@vmware.com> 4.2.0-11
- Revert CONFIG_HZ=250
* Fri Jan 22 2016 Alexey Makhalov <amakhalov@vmware.com> 4.2.0-10
- Fix for CVE-2016-0728
* Wed Jan 13 2016 Alexey Makhalov <amakhalov@vmware.com> 4.2.0-9
- CONFIG_HZ=250
* Tue Jan 12 2016 Mahmoud Bassiouny <mbassiouny@vmware.com> 4.2.0-8
- Remove rootfstype from the kernel parameter.
* Mon Jan 04 2016 Harish Udaiya Kumar <hudaiyakumar@vmware.com> 4.2.0-7
- Disabled all the tracing options in kernel config.
- Disabled preempt.
- Disabled sched autogroup.
* Thu Dec 17 2015 Harish Udaiya Kumar <hudaiyakumar@vmware.com> 4.2.0-6
- Enabled kprobe for systemtap & disabled dynamic function tracing in config
* Fri Dec 11 2015 Harish Udaiya Kumar <hudaiyakumar@vmware.com> 4.2.0-5
- Added oprofile kernel driver sub-package.
* Fri Nov 13 2015 Mahmoud Bassiouny <mbassiouny@vmware.com> 4.2.0-4
- Change the linux image directory.
* Wed Nov 11 2015 Harish Udaiya Kumar <hudaiyakumar@vmware.com> 4.2.0-3
- Added the build essential files in the dev sub-package.
* Mon Nov 09 2015 Vinay Kulkarni <kulkarniv@vmware.com> 4.2.0-2
- Enable Geneve module support for generic kernel.
* Fri Oct 23 2015 Harish Udaiya Kumar <hudaiyakumar@vmware.com> 4.2.0-1
- Upgraded the generic linux kernel to version 4.2.0 & and updated timer handling to full tickless mode.
* Tue Sep 22 2015 Harish Udaiya Kumar <hudaiyakumar@vmware.com> 4.0.9-5
- Added driver support for frame buffer devices and ACPI
* Wed Sep 2 2015 Alexey Makhalov <amakhalov@vmware.com> 4.0.9-4
- Added mouse ps/2 module.
* Fri Aug 14 2015 Alexey Makhalov <amakhalov@vmware.com> 4.0.9-3
- Use photon.cfg as a symlink.
* Thu Aug 13 2015 Alexey Makhalov <amakhalov@vmware.com> 4.0.9-2
- Added environment file(photon.cfg) for grub.
* Wed Aug 12 2015 Sharath George <sharathg@vmware.com> 4.0.9-1
- Upgrading kernel version.
* Wed Aug 12 2015 Alexey Makhalov <amakhalov@vmware.com> 3.19.2-5
- Updated OVT to version 10.0.0.
- Rename -gpu-drivers to -drivers-gpu in accordance to directory structure.
- Added -sound package/
* Tue Aug 11 2015 Anish Swaminathan<anishs@vmware.com> 3.19.2-4
- Removed Requires dependencies.
* Fri Jul 24 2015 Harish Udaiya Kumar <hudaiyakumar@gmail.com> 3.19.2-3
- Updated the config file to include graphics drivers.
* Mon May 18 2015 Touseef Liaqat <tliaqat@vmware.com> 3.13.3-2
- Update according to UsrMove.
* Wed Nov 5 2014 Divya Thaluru <dthaluru@vmware.com> 3.13.3-1
- Initial build. First version
