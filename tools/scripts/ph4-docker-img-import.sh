#!/bin/bash

if [ $# -ne 3 ]; then
  echo "$0: ERROR: invalid number of args" 1>&2
  exit 1
fi

img_url=$1
img_tag=$2
ph_builder_tag=$3

ret="$(docker image inspect -f {{.Comment}} ${img_tag} 2>/dev/null)"
if [ $? -eq 0 ]; then
  ret="$(echo ${ret} | cut -d' ' -f3)"
else
  ret=""
fi

wget_retry() {
  local url="$1"
  local out="$2"
  local max_attempts="${3:-8}"
  local attempt

  for attempt in $(seq 1 "${max_attempts}"); do
    if wget -q -O "${out}" "${url}"; then
      return 0
    fi

    if [ "${attempt}" -lt "${max_attempts}" ]; then
      sleep_sec=$((attempt * 10))
      echo "WARN: wget attempt ${attempt}/${max_attempts} failed for ${url}; retrying in ${sleep_sec}s..." >&2
      sleep "${sleep_sec}"
    fi
  done

  return 1
}

if [ "${ret}" != "${img_url}" ]; then
  docker rmi -f "${img_tag}" "${ph_builder_tag}"

  echo "Creating photon builder docker image ..."

  tmp_dir="${PWD}"
  tmp_tar="$(mktemp -p "${tmp_dir}" photon-rootfs.XXXXXX.tar.gz)" || exit 1
  trap 'rm -f "${tmp_tar}"' EXIT

  if ! wget_retry "${img_url}" "${tmp_tar}"; then
    echo "ERROR: wget of ${img_url} failed" >&2
    exit 1
  fi

  if ! docker import "${tmp_tar}" "${img_tag}"; then
    echo "ERROR: docker import of ${img_url} docker image failed" 1>&2
    exit 1
  fi

  if [ "$(rpm -E %{_db_backend})" = "sqlite" ]; then
    echo "Host's rpm supports sqlite"
    exit 0
  fi

  tmp_tag="$(mktemp -t photon_builder.XXXX -u | cut -d'/' -f3)"
  if ! docker run --name "${tmp_tag}" --net=host --privileged "${img_tag}" /bin/bash -c "tdnf install -y rpm" 1>/dev/null; then
    docker rmi -f "${img_tag}"
    echo "ERROR: docker run ${tmp_tag} failed" 1>&2
    exit 1
  fi

  if ! docker stop "${tmp_tag}" 1>/dev/null; then
    docker rm -f "${tmp_tag}"
    docker rmi -f "${img_tag}"
    echo "ERROR: docker stop ${tmp_tag} failed" 1>&2
    exit 1
  fi

  if ! docker commit "${tmp_tag}" "${ph_builder_tag}" 1>/dev/null; then
    docker rm -f "${tmp_tag}"
    docker rmi -f "${img_tag}"
    echo "ERROR: docker commit ${tmp_tag} failed" 1>&2
    exit 1
  fi

  if ! docker rm -f "${tmp_tag}" 1>/dev/null; then
    docker rmi -f "${img_tag}"
    echo "ERROR: docker rm -f ${tmp_tag} failed" 1>&2
    exit 1
  fi
fi

exit 0
