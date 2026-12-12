AWK=/usr/bin/awk
CAT=/usr/bin/cat
CHMOD=/usr/bin/chmod
CHOWN=/usr/bin/chown
CP=/usr/bin/cp
DIRNAME=/usr/bin/dirname
FIND=/usr/bin/find
GREP=/usr/bin/grep
LN=/usr/bin/ln
LOGGER=/usr/bin/logger
MKDIR=/usr/bin/mkdir
MKTEMP=/usr/bin/mktemp
MV=/usr/bin/mv
PRINTF=/usr/bin/printf
RM=/usr/bin/rm
RPM=/usr/bin/rpm
RPMDB=/usr/bin/rpmdb
SED=/usr/bin/sed
SORT=/usr/bin/sort
STAT=/usr/bin/stat
STDBUF=/usr/bin/stdbuf
SYSTEMCTL=/usr/bin/systemctl
TDNF='/usr/bin/tdnf --noautoremove'
TEE=/usr/bin/tee
TR=/usr/bin/tr
TRUE=/usr/bin/true
UNIQ=/usr/bin/uniq
WC=/usr/bin/wc

KERNEL_CORE_PATTERN_FILE='/proc/sys/kernel/core_pattern'
DISABLE_COREDUMP_PATTERN="| $TRUE"

OLD_RPMDB_PATH=/var/lib/rpm
NEW_RPMDB_PATH=/usr/lib/sysimage

EC_TDNF_ASSUMENO=8    # exit code of tdnf when invoked with --assumeno

PH3RPMTAG=ph3
PH4RPMTAG=ph4
PH5RPMTAG=ph5

ERETRY_EAGAIN=11
ERETRY_EINVAL=22
