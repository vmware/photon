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
TR=/usr/bin/tr
UNIQ=/usr/bin/uniq
WC=/usr/bin/wc

# Store metadata for persistent informaiton in the map
declare -A STATE_FILES_MAP=(
  [BOOTID]=bootid
  [ROOT]=root-device-name
  [BACKUP_LOC]=backup-location
  [REPLACED_PKGS_DATA]=replaced-packages-data
  [EXTRA_ERASED_PKGS_DATA]=extra-erased-packages-data
  [CMDLINE]=cmdline
  [DEPRECATED_PKGS_DATA]=deprecated-packages-data
  [STEPFAILED]=failed-step
)

RPMDB_PATH=/usr/lib/sysimage

EC_TDNF_ASSUMENO=8    # exit code of tdnf when invoked with --assumeno

PH3RPMTAG=ph3
PH4RPMTAG=ph4
PH5RPMTAG=ph5

ERETRY_EAGAIN=11
ERETRY_EINVAL=22
ERROR_FATAL=63
