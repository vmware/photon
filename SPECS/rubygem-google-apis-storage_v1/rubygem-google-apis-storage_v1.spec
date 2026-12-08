%global build_if %{photon_subrelease} >= 91
%global debug_package %{nil}
%global gemdir %(IFS=: R=($(gem env gempath)); echo ${R[${#R[@]}-1]})
%global gem_name google-apis-storage_v1

Summary:        This is a simple REST client for Cloud Storage JSON API V1
Name:           rubygem-google-apis-storage_v1
Version:        0.59.0
Release:        3%{?dist}
Group:          Development/Languages
Vendor:         VMware, Inc.
Distribution:   Photon
URL:            https://rubygems.org/gems/%{gem_name}

Source0: https://rubygems.org/downloads/%{gem_name}-%{version}.gem

Source1: license.txt
%include %{SOURCE1}

BuildRequires: ruby-devel
BuildRequires: rubygem-retriable
BuildRequires: rubygem-addressable
BuildRequires: rubygem-googleauth
BuildRequires: rubygem-httpclient
BuildRequires: rubygem-google-apis-core

Requires: ruby
Requires: rubygem-retriable
Requires: rubygem-addressable
Requires: rubygem-googleauth
Requires: rubygem-httpclient
Requires: rubygem-google-apis-core

%description
This is the simple REST client for Cloud Storage JSON API V1.
Simple REST clients are Ruby client libraries that provide access to Google services
via their HTTP REST API endpoints. These libraries are generated and updated
automatically based on the discovery documents published by the service, and they
handle most concerns such as authentication, pagination, retry, timeouts, and logging.
You can use this client to access the Cloud Storage JSON API, but note that some services
may provide a separate modern client that is easier to use.

%prep
%gem_unpack %{SOURCE0}

%build
%gem_build

%install
%gem_install

%clean
rm -rf %{buildroot}/*

%files
%defattr(-,root,root,-)
%{gemdir}

%changelog
* Tue Dec 08 2026 Shivani Agarwal <shivani.agarwal@broadcom.com> 0.59.0-3
- Bump release for rubygem-addressable upgrade
* Fri May 15 2026 Vamsi Krishna Brahmajosyula <vamsi-krishna.brahmajosyula@broadcom.com> 0.59.0-2
- Extended to build for subrelease 91 and above
* Mon Jan 19 2026 Shivani Agarwal <shivani.agarwal@broadcom.com> 0.59.0-1
- Update to version 0.59.0
* Tue May 06 2025 Shivani Agarwal <shivani.agarwal@broadcom.com> 0.49.0-2
- Spec bump with ruby upgrade
* Fri Feb 07 2025 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 0.49.0-1
- Initial version.
