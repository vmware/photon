# CVE patches shared across all Linux kernel flavours
# Patch range reserved: 3000–3999
# DO NOT add non-CVE patches to this file.

# Fix CVE-2017-1000252
Patch3000: KVM-Don-t-accept-obviously-wrong-gsi-values-via-KVM_.patch

# Fixes CVE-2025-40158, CVE-2025-68745, CVE-2026-63872, CVE-2026-64076, CVE-2026-64077
Patch3020: 0001-esp-fix-page-frag-reference-leak-on-skb_to_sgvec-failure.patch
# Fixes CVE-2026-52988, CVE-2026-52991, CVE-2026-53089, CVE-2026-53091
Patch3026: 0001-cgroup-psi-Set-of-priv-to-NULL-upon-file-release.patch
Patch3030: 0001-net_sched-make-room-for-struct-qdisc_skb_cb-pkt_segs.patch
Patch3031: 0002-net-init-shinfo-gso_segs-from-qdisc_pkt_len_init.patch
Patch3032: 0003-net_sched-initialize-qdisc_skb_cb-skb-pkt_segs-in-qd.patch
Patch3033: 0004-net-use-qdisc_pkt_len_segs_init-in-sch_handle_ingres.patch
Patch3034: 0005-net-dropreason-add-SKB_DROP_REASON_RECURSION_LIMIT.patch
Patch3035: 0006-net-plumb-drop-reasons-to-__dev_queue_xmit.patch
Patch3040: 0001-netfs-Fix-missing-barriers-when-accessing-stream-sub.patch
Patch3042: 0001-netfs-Fix-netfs_read_to_pagecache-to-pause-on-subreq.patch
Patch3046: 0001-netfs-Fix-barriering-when-walking-subrequest-list.patch
Patch3056: 0003-netfs-Fix-potential-for-tearing-in-remote_i_size-and.patch
Patch3057: 0004-cifs-Fix-undefined-variables.patch
Patch3061: 0001-netfilter-x_tables-add-and-use-xt_unregister_table_p.patch
Patch3063: 0002-netfilter-x_tables-add-and-use-xtables_unregister_ta.patch
Patch3065: 0001-fbdev-bound-mode-sysfs-output-to-the-sysfs-buffer.patch
Patch3074: 0002-fbdev-serialize-mode-sysfs-access-with-lock_fb_info.patch
# Fixes CVE-2026-63858
Patch3093: 0001-netfilter-nf_tables-avoid-false-positive-lockdep-flowtables.patch
Patch3094: 0002-netfilter-nf_tables-avoid-false-positive-lockdep-basechain.patch
Patch3096: 0004-netfilter-nf_tables-add-hook-transactions-for-device.patch
Patch3102: 0001-net-mlx5-LAG-Fix-off-by-one-in-single-FDB-error-rol.patch
# Fixes CVE-2026-72355, CVE-2026-80670, CVE-2026-89637
Patch3107: 0001-perf-stat-Bounds-check-CPU-index-in-topology-aggrega.patch
Patch3108: 0001-smb-client-fix-UAF-and-buffer-leak-in-cifs_check_tra.patch
Patch3109: 0002-perf-stat-Introduce-perf_env__get_cpu_topology-to-gu.patch
Patch3110: 0003-perf-tools-Use-perf_env__get_cpu_topology-in-machine.patch
Patch3113: 0002-ceph-fix-use-after-free-in-check_new_map-after-early.patch
Patch3123: 0001-wifi-mac80211-fix-slab-out-of-bounds-read-in-ieee802.patch
# Fixes CVE-2026-92500
Patch3125: 0001-ext4-use-fsdata-to-track-inline-data-write-state-and.patch
# BEGIN CVE-2026-72283
Patch3126: 0001-KVM-x86-Nullify-irqfd-producer-if-updating-IRTE-for.patch
# END CVE-2026-72283
# BEGIN CVE-2026-90317
Patch3127: 0001-bpf-Invalidate-RCU-pointers-after-final-spin-unlock.patch
# END CVE-2026-90317
# BEGIN CVE-2026-90401
Patch3128: 0001-md-remove-REQ_NOWAIT-support-from-raid1-10-456.patch
# END CVE-2026-90401
# BEGIN CVE-2026-63941
Patch3129: 0001-KVM-arm64-Extend-masking-facility-to-arbitrary-regis.patch
Patch3130: 0002-KVM-arm64-Mark-set_sysreg_masks-as-inline-to-avoid-b.patch
Patch3131: 0003-KVM-arm64-nv-Return-correct-RES0-bits-for-FGT-regist.patch
Patch3132: 0004-KVM-arm64-Correctly-cap-ZCR_EL2-provided-by-a-guest-.patch
# END CVE-2026-63941
# BEGIN CVE-2026-98376
Patch3133: 0001-bpf-Use-array_map_meta_equal-for-percpu-array-inner-.patch
# END CVE-2026-98376
# BEGIN CVE-2026-80542
Patch3134: 0001-drm-amd-display-Fix-NULL-pointer-dereference-in-amdg.patch
# END CVE-2026-80542
# BEGIN CVE-2026-98284
Patch3135: 0001-netlink-do-not-free-nlk-groups-while-lockless-reader.patch
# END CVE-2026-98284
# BEGIN CVE-2026-89632
Patch3136: 0001-smb-client-fix-use-before-check-of-ReparseDataLength.patch
# END CVE-2026-89632
# BEGIN CVE-2026-98330
Patch3137: 0001-wifi-cfg80211-restore-netns_immutable-on-failures.patch
Patch3138: 0002-wifi-cfg80211-undo-netns-switch-if-renaming-the-wiph.patch
Patch3139: 0003-wifi-cfg80211-get-the-wiphy-out-of-a-dying-network-n.patch
# END CVE-2026-98330
# BEGIN CVE-2026-98589
Patch3140: 0001-bpf-Reject-pkt-arguments-in-mutating-subprogs.patch
# END CVE-2026-98589
# BEGIN CVE-2026-98814
Patch3141: 0001-nvme-fix-command-effects-log-lifetime-for-multipath-.patch
# END CVE-2026-98814
# BEGIN CVE-2026-139120
Patch3142: 0001-block-move-blk_mq_add_queue_tag_set-after-blk_mq_map.patch
Patch3143: 0002-blk-mq-set-up-a-queue-under-tag_list_lock.patch
# END CVE-2026-139120
# BEGIN CVE-2026-52953
Patch3144: 0001-iommu-vt-d-Consolidate-the-struct-dev_pasid_info-add.patch
Patch3145: 0002-iommu-vt-d-Fix-oops-due-to-out-of-scope-access.patch
# END CVE-2026-52953
