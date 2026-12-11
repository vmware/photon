%global build_if %{photon_subrelease} >= 91
%global debug_package %{nil}
%global gemdir %(IFS=: R=($(gem env gempath)); echo ${R[${#R[@]}-1]})
%global gem_name ronn

Name: rubygem-ronn
Version:        0.7.3
Release:        9%{?dist}
Summary:        manual authoring tool
Group:          Development/Languages
URL:            https://rubygems.org/gems/%{gem_name}/versions/%{version}
Vendor:         VMware, Inc.
Distribution:   Photon

Source0:        https://rubygems.org/downloads/%{gem_name}-%{version}.gem

Patch0:         ronn-template-path-array.patch

Source1: license.txt
%include %{SOURCE1}

BuildRequires: ruby-devel
BuildRequires: rubygem-mustache
BuildRequires: rubygem-rdiscount
BuildRequires: rubygem-hpricot

Requires:       ruby
Requires:       rubygem-hpricot
Requires:       rubygem-mustache
Requires:       rubygem-rdiscount

%description
Ronn converts textfiles to standard roff-formatted UNIX manpages or HTML

%prep
%gem_unpack %{SOURCE0}
%autopatch -p1

%build
%gem_build

%install
%gem_install

%files
%defattr(-,root,root,-)
%{gemdir}

%changelog
* Fri Dec 11 2026 Michelle Wang <michelle.wang@broadcom.com> 0.7.3-9
- Fix build/runtime with rubygem-mustache 1.1.3, where template_path is an Array
* Fri May 15 2026 Vamsi Krishna Brahmajosyula <vamsi-krishna.brahmajosyula@broadcom.com> 0.7.3-8
- Extended to build for subrelease 91 and above
* Thu Apr 09 2026 Shivani Agarwal <shivani.agarwal@broadcom.com> 0.7.3-7
- bump version with rubygem-rdiscount upgrade
* Mon Jan 19 2026 Shivani Agarwal <shivani.agarwal@broadcom.com> 0.7.3-6
- bump version with ruby upgrade
* Tue May 06 2025 Shivani Agarwal <shivani.agarwal@broadcom.com> 0.7.3-5
- Spec bump with ruby upgrade
* Mon Mar 03 2025 Shreenidhi Shedi <shreenidhi.shedi@broadcom.com> 0.7.3-4
- Build gems properly
* Wed Dec 11 2024 Shivani Agarwal <shivani.agarwal@broadcom.com> 0.7.3-3
- Release bump for SRP compliance
* Fri Nov 25 2022 Shivani Agarwal <shivania2@vmware.com> 0.7.3-2
- Version bump to build with new ruby
* Thu Sep 17 2020 Him Kalyan Bordoloi <bordoloih@vmware.com> 0.7.3-1
- Initial build
