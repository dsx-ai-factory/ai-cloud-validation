<!-- GENERATED FILE - DO NOT EDIT BY HAND. Source: software-reference-requirements.yaml. Run `make plan`. -->

# Software Reference Requirements

This document lists requirements from the *NCP Software Reference Guide* (NSRG) v0.7.

> Structured source of record: `software-reference-requirements.yaml` (version 0.7).
> `NSRG` requirements quote [the guide](../references/ncp-software-reference-guide-v0.7.md); rows marked ↳ are sub-requirements
> written from test summaries. Tests come from the traceability matrix.
> Edit the YAML, not this file.

## Introduction

### Introduction

| Req ID | Description | Section | Tests |
| :----- | :---------- | :------ | :---- |
| NSRG001 | This document outlines a software architecture (called the NCP Software Reference Guide) intended to help NVIDIA Cloud Partners (NCPs) - sometimes called operators - build a performant, cost-effective, multi-tenant infrastructure stack for large scale AI training and inference workloads. | [Introduction](../references/ncp-software-reference-guide-v0.7.md#introduction) | `CP07-01`, `CP08-01`, `CP09-01`, `CP10-01` |
| ↳ CP07 | Create tenants |  | `CP07-01` |
| ↳ CP08 | Retrieve list of tenants |  | `CP08-01` |
| ↳ CP09 | Retrieve info about individual tenant |  | `CP09-01` |
| ↳ CP10 | Delete Tenant |  | `CP10-01` |
| NSRG002 | This term refers to a CSP-like (Cloud Service Provider) elastic cloud environment where compute, networking and storage resources are allocated in an on-demand model and not statically allocated. | [Introduction](../references/ncp-software-reference-guide-v0.7.md#introduction) |  |

## Data Center Architecture

### Networking

| Req ID | Description | Section | Tests |
| :----- | :---------- | :------ | :---- |
| NSRG003 | There are four unique networks within the NVIDIA NCP HWRA data center. | [Networking](../references/ncp-software-reference-guide-v0.7.md#networking) | `BMAAS06-01`, `VMAAS14-01` |
| ↳ BMAAS06 | Nodes can communicate across ethernet, infiniband, and NVLink (Bare Metal) |  | `BMAAS06-01` |
| ↳ VMAAS14 | Nodes can communicate across ethernet, infiniband, and NVLink (VM) |  | `VMAAS14-01` |
| NSRG004 | SMN - Secure Management Network: This out-of-band management network provides a secure and high reliability network to configure and manage the entire data center. | [Networking](../references/ncp-software-reference-guide-v0.7.md#networking) | `CNP10-01`, `SEC12-01`, `SEC12-02`, `SEC12-03` |
| NSRG005 | NVLink - Also known as scale up, this is the high bandwidth domain within a single rack providing local GPU to GPU communication. One domain per GPU rack. | [Networking](../references/ncp-software-reference-guide-v0.7.md#networking) | `NET02-02` |

### Storage

| Req ID | Description | Section | Tests |
| :----- | :---------- | :------ | :---- |
| NSRG006 | The NCP Software Reference Guide assumes most infrastructure providers will provide access to remote block, high speed file system, and object storage as there are well known uses for all three across a variety of AI workloads. | [Storage](../references/ncp-software-reference-guide-v0.7.md#storage) | `HSS07-01`, `HSS09-01` |

### Data Center View

| Req ID | Description | Section | Tests |
| :----- | :---------- | :------ | :---- |
| NSRG007 | DC Edge Cluster: Networking interface to the outside world including firewalls | [Data Center View](../references/ncp-software-reference-guide-v0.7.md#data-center-view) |  |

## NCP Software Reference Guide Introduction

### Tenant Compute View

| Req ID | Description | Section | Tests |
| :----- | :---------- | :------ | :---- |
| NSRG008 | Infrastructure-as-a-Service (IaaS) - This layer is responsible for both Bare Metal (BM) and Virtual Machines (VM) as consumable infrastructure - An NCP may choose to offer just bare metal, just virtual machines or both depending on their needs. | [Tenant Compute View](../references/ncp-software-reference-guide-v0.7.md#tenant-compute-view) | `BMAAS03-01`, `VMAAS01-01` |
| ↳ BMAAS03 | A running node can be accessed via SSH/Teleport for further configuration (Bare Metal) |  | `BMAAS03-01` |
| ↳ VMAAS01 | A running node can be accessed via SSH/Teleport for further configuration (VM) |  | `VMAAS01-01` |
| NSRG009 | While in the ideal world this implies a robust service that responds to User Interface (UI) or Application Programming Interface (API) calls and creates isolated and fully sanitized resources, this can also be any process that can define and create infrastructure for a tenant. | [Tenant Compute View](../references/ncp-software-reference-guide-v0.7.md#tenant-compute-view) |  |
| NSRG010 | The managed K8s solution provides the end user with all the advantages of K8s (extensibility, modularity, API driven, auto-scaling, simplified scheduling, etc) while providing the operational abstraction and automation of a managed service. | [Tenant Compute View](../references/ncp-software-reference-guide-v0.7.md#tenant-compute-view) | `K8S05-01`, `K8S08-01`, `K8S09-01`, `K8S10-01`, `K8S34-01`, `K8S38-01`, `K8S39-01` |
| ↳ K8S38 | A tenant shall be able to exercise the complete managed Kubernetes control plane lifecycle through the tenant-facing API/CLI. The tenant initiates create, read, update, and delete operations, including requesting a supported control plane version update; the platform operator executes the managed operation and exposes status until the requested version and terminal state are reached. Application continuity during the update is covered separately by K8S09. |  | `K8S38-01` |
| ↳ K8S39 | Be able to run k8s workloads |  | `K8S39-01` |
| ↳ K8S34 | validate adherence to upstream proxy requirements (service to pod load balancing, acces to internal services) |  | `K8S34-01` |
| NSRG011 | It handles job queuing, prioritization, and execution, making it the backbone of many supercomputers and research clusters. | [Tenant Compute View](../references/ncp-software-reference-guide-v0.7.md#tenant-compute-view) | `SLURM01-01`, `SLURM02-01`, `SLURM03-01`, `SLURM04-01`, `SLURM05-01`, `SLURM06-01`, `SLURM09-01`, `SLURM10-01` |
| ↳ SLURM01 | Create a SLURM instance using the software platform |  | `SLURM01-01` |
| ↳ SLURM02 | SlurmInfoAvailable |  | `SLURM02-01` |
| ↳ SLURM03 | SlurmPartition cpu and gpu |  | `SLURM03-01` |
| ↳ SLURM04 | SlurmJobSubmission |  | `SLURM04-01` |
| ↳ SLURM05 | SlurmGpuAllocation 1gpu and 2gpu |  | `SLURM05-01` |
| ↳ SLURM06 | SlurmNodeJobExecution cpu and gpu |  | `SLURM06-01` |
| ↳ SLURM09 | SlurmSbatchWorkload gpu and cpu |  | `SLURM09-01` |
| ↳ SLURM10 | SlurmSbatchWorkload-inline |  | `SLURM10-01` |
| NSRG012 | These workloads (business logic, load balancers, database service, etc) must be serviced as first-class citizens by the NCP software stack and may garner different choices. | [Tenant Compute View](../references/ncp-software-reference-guide-v0.7.md#tenant-compute-view) |  |

## Infrastructure-as-a-Service Architecture

### Cloud Control Plane (CCP)

| Req ID | Description | Section | Tests |
| :----- | :---------- | :------ | :---- |
| NSRG013 | The Cloud Control Plane, which is sometimes called a Cloud Management System (CMS) or Cloud Management Platform (CMP), is the public facing control plane for the IaaS environment. It provides users and administrators an interface to provision and manage compute, networking, and storage. | [Cloud Control Plane (CCP)](../references/ncp-software-reference-guide-v0.7.md#cloud-control-plane-ccp) |  |
| NSRG014 | Provides the control plane API / UI to admins and users | [Cloud Control Plane (CCP)](../references/ncp-software-reference-guide-v0.7.md#cloud-control-plane-ccp) | `CP03-01`, `CTRL01-01` |
| ↳ CP03 | Make sure we can ping the control plane, or get a heart beat/status code |  | `CP03-01` |
| ↳ CTRL01 | Needs to have an API we can access from our tests to do actions |  | `CTRL01-01` |
| NSRG015 | Authenticates and authorizes access via IAM (Identity and Access Management) | [Cloud Control Plane (CCP)](../references/ncp-software-reference-guide-v0.7.md#cloud-control-plane-ccp) | `AUTH01-01`, `CP05-01`, `CP06-01`, `CP11-01`, `IAM01-01`, `IAM02-01`, `IAM03-01`, `SEC01-01` |
| ↳ AUTH01 | CRUD an SSH/Teleport compatible public key for system login |  | `AUTH01-01` |
| ↳ IAM01 | Create user and log in as that user |  | `IAM01-01` |
| ↳ IAM02 | Delete user |  | `IAM02-01` |
| ↳ IAM03 | Validate that a user created can access the API and authorized resources |  | `IAM03-01` |
| ↳ CP05 | Access keys can be created, received, used to log in |  | `CP05-01` |
| ↳ CP06 | Access keys can expire or be disabled |  | `CP06-01` |
| ↳ CP11 | Add user to tenant |  | `CP11-01` |
| NSRG016 | Enforces per-tenant quotas | [Cloud Control Plane (CCP)](../references/ncp-software-reference-guide-v0.7.md#cloud-control-plane-ccp) | `VMAAS04-01` |
| ↳ VMAAS04 | Tenant cannot allocate more VMs than their quota allows |  | `VMAAS04-01` |

### Compute Service

| Req ID | Description | Section | Tests |
| :----- | :---------- | :------ | :---- |
| NSRG017 | Instance Lifecycle (create, start/stop, terminate, reboot, placement) | [Compute Service](../references/ncp-software-reference-guide-v0.7.md#compute-service) | `AUTH02-01`, `CNP01-01`, `CNP01-02`, `CNP01-03`, `CNP01-05`, `CNP01-06`, `CNP01-07`, `CNP01-08`, `CNP01-09`, `CNP01-10`, `CNP01-11`, `CNP01-12`, `CNP01-13`, `CNP01-14`, `CNP01-15` |
| ↳ AUTH02 | Spin up an instance which uses a specified key |  | `AUTH02-01` |
| NSRG018 | Instance Management (ex. Get VM Status, Attach Volume) | [Compute Service](../references/ncp-software-reference-guide-v0.7.md#compute-service) |  |
| NSRG019 | Monitor Instance (get logs, get metrics) | [Compute Service](../references/ncp-software-reference-guide-v0.7.md#compute-service) | `BMAAS07-01`, `CNP06-01`, `CNP06-02`, `CNP06-03`, `TELEM02-01`, `TELEM03-01` |
| ↳ BMAAS07 | Check for any per-host status log over time. |  | `BMAAS07-01` |
| ↳ TELEM02 | Read only access to a BMaaS system's serial console |  | `TELEM02-01` |
| ↳ TELEM03 | Read only access to a VM serial console |  | `TELEM03-01` |
| NSRG020 | Instance Networking (Assign IP to Instance, attach virtual NIC to instance) | [Compute Service](../references/ncp-software-reference-guide-v0.7.md#compute-service) | `SDN05-01` |
| NSRG021 | Sanitize compute resources between tenants | [Compute Service](../references/ncp-software-reference-guide-v0.7.md#compute-service) | `SEC21-01`, `SEC21-02`, `SEC21-03` |
| NSRG022 | The Compute Service must deal with things like instance placement to optimize network traffic and proximity to other tenant resources, bin-packing VMs into the physical machines, managing Compute Service-managed (active) machine inventory and status, keeping firmware up-to-date, keeping hypervisors / OSes patched, and many other things. | [Compute Service](../references/ncp-software-reference-guide-v0.7.md#compute-service) | `ATTEST02-01`, `BFX03-02`, `CNP01-04`, `CNP09-01`, `VMAAS05-01` |
| ↳ ATTEST02 | Check that an updated BIOS is installed on all hardware |  | `ATTEST02-01` |
| ↳ VMAAS05 | Check that the host OS is a known acceptable image (like Ubuntu/DGXOS) |  | `VMAAS05-01` |
| NSRG023 | This includes the initial discovery and ingestion of the physical machines into the database, running the placement algorithm to decide which to provision (VM-enabled or BM), provisioning the physical machines, and wiping the machines between tenants. | [Compute Service](../references/ncp-software-reference-guide-v0.7.md#compute-service) | `HWING01-01`, `HWING02-01` |
| ↳ HWING01 | Makes sure that all hardware under test has been ingested, and matches the provided hardware |  | `HWING01-01` |
| ↳ HWING02 | Make sure that a device can be removed from the system |  | `HWING02-01` |
| NSRG024 | It also does firmware updates, BMC management, IP allocation, OS installs, and several other requirements. | [Compute Service](../references/ncp-software-reference-guide-v0.7.md#compute-service) |  |
| NSRG025 | Instance Database - maintains information on all physical machines and instances that it manages. | [Compute Service](../references/ncp-software-reference-guide-v0.7.md#compute-service) | `RESDB01-01` |
| ↳ RESDB01 | Verify that all resources assigned to the cluster are accounted for |  | `RESDB01-01` |
| NSRG026 | VM Control Plane - This is responsible for receiving BM machines from the Machine Lifecycle Manager and responding to any virtualized instance requests from the CCP. | [Compute Service](../references/ncp-software-reference-guide-v0.7.md#compute-service) | `IMG03-01` |
| ↳ IMG03 | Verify that an VM image with full NVIDIA support is readily available |  | `IMG03-01` |
| NSRG027 | The provision agent can be used to test the node, update all the firmware on the platform, and install a Bare Metal image (tenant OS and cloud-init configuration) or Virtual Machine image (base OS/hypervisor + core components). | [Compute Service](../references/ncp-software-reference-guide-v0.7.md#compute-service) | `BOOT01-01`, `BOOT01-02`, `BOOT01-03`, `BOOT01-04`, `BOOT01-05`, `BOOT03-01`, `BOOT03-02`, `IMG01-01`, `IMG02-01` |
| ↳ IMG01 | Verify that an OS image (iso file) with full NVIDIA support is readily available |  | `IMG01-01` |
| ↳ IMG02 | Verify that an OS install configuration (e.g. iPXE config like Carbide) with full NVIDIA support is readily available |  | `IMG02-01` |

### Software Defined Network (SDN) Layer

| Req ID | Description | Section | Tests |
| :----- | :---------- | :------ | :---- |
| NSRG028 | This is crucial for a data center being operated to provide dynamic compute-on-demand services, with the SDN layer enabling automation, scalability, and multi-tenant isolation. | [Software Defined Network (SDN) Layer](../references/ncp-software-reference-guide-v0.7.md#software-defined-network-sdn-layer) |  |
| NSRG029 | Provides the control plane API to define the logical network | [Software Defined Network (SDN) Layer](../references/ncp-software-reference-guide-v0.7.md#software-defined-network-sdn-layer) |  |
| NSRG030 | Handles the book keeping aspects of the API calls (e.g. assigning VPC ID & CIDR, creates database entries, allocates VNIs, etc) | [Software Defined Network (SDN) Layer](../references/ncp-software-reference-guide-v0.7.md#software-defined-network-sdn-layer) | `K8S31-01`, `NET03-01`, `SDN04-01` |
| NSRG031 | Does IP Address Management (IPAM) and provides DHCP Service | [Software Defined Network (SDN) Layer](../references/ncp-software-reference-guide-v0.7.md#software-defined-network-sdn-layer) | `IPAM01-01`, `IPAM02-01`, `SDN11-01` |
| ↳ IPAM01 | Check that IP addresses are managed by the platform, and that DHCP is able to provide IP addresses |  | `IPAM01-01` |
| ↳ IPAM02 | Check that IP addresses are managed sensibly as VPCs are configured (Move to SDN section?) |  | `IPAM02-01` |
| ↳ SDN11 | Support Stable Private IP allocations, where if a VM crashes and restarts the same IP address remains pinned until the node is deleted |  | `SDN11-01` |
| NSRG032 | Switch OS’s: MLNX-OS for the IB Switches and Cumulus for the Spectrum Switches to manage network operations in a Linux-based OS. | [Software Defined Network (SDN) Layer](../references/ncp-software-reference-guide-v0.7.md#software-defined-network-sdn-layer) | `NETMGMT01-01` |
| ↳ NETMGMT01 | Verify that all switches in the are reachable and healthy (SSH, API, etc) |  | `NETMGMT01-01` |
| NSRG033 | NMX-Controller and NMX-Telemetry run on the switch node while NMX-M can aggregate the management of a cluster of NVLink switches. | [Software Defined Network (SDN) Layer](../references/ncp-software-reference-guide-v0.7.md#software-defined-network-sdn-layer) | `OBS09-01`, `TELEM08-01` |
| ↳ OBS09 | Verify telemetry is available for NVSwitch Fabric (GB200+) |  | `OBS09-01` |
| ↳ TELEM08 | Verify NVLink metrics are available from the switch perspective (port-level counters, error rates) |  | `TELEM08-01` |
| NSRG034 | UFM - similar to NMX-M for NVLink, UFM is the control and management plane for an IB fabric. | [Software Defined Network (SDN) Layer](../references/ncp-software-reference-guide-v0.7.md#software-defined-network-sdn-layer) | `OBS12-01`, `OBS13-01` |
| ↳ OBS12 | Verify Subnet Manager logs are available (where applicable) |  | `OBS12-01` |
| ↳ OBS13 | Verify UFM Event logs are available |  | `OBS13-01` |

### Creating VPCs

| Req ID | Description | Section | Tests |
| :----- | :---------- | :------ | :---- |
| NSRG035 | As described, the primary role of the SDN controller is to build the intended VPCs based on the network manager requests. | [Creating VPCs](../references/ncp-software-reference-guide-v0.7.md#creating-vpcs) | `SDN01-01`, `SDN01-02`, `SDN01-03`, `SDN01-04` |
| NSRG036 | To correctly create a VPC for one or more tenants, it is imperative to partition all three networks a tenant can access. | [Creating VPCs](../references/ncp-software-reference-guide-v0.7.md#creating-vpcs) |  |
| NSRG037 | The SDN Controller is responsible for configuring the network overlay offload functionality (e.g. VxLAN or GENEVE) for the tenant VPC in the DPU via SMN issued commands. | [Creating VPCs](../references/ncp-software-reference-guide-v0.7.md#creating-vpcs) | `SDN04-02` |
| NSRG038 | For Infiniband, the IB switches support the concept of a Partition Key, or PKEY. This is a 16-bit key that effectively identifies which VPC to send the IB packet on. | [Creating VPCs](../references/ncp-software-reference-guide-v0.7.md#creating-vpcs) | `SDN04-03`, `SDN04-04` |
| NSRG039 | The specific queue-pair to VPC/PKEY mapping is configured by the subnet manager of UFM. | [Creating VPCs](../references/ncp-software-reference-guide-v0.7.md#creating-vpcs) | `SDN04-05` |

### Other Network Constructs to Consideration

| Req ID | Description | Section | Tests |
| :----- | :---------- | :------ | :---- |
| NSRG040 | The Shared Services Network (or Shared Network for short) provides access to shared operational services like a container/image registry, IAM Gateway, and monitoring/ logging. | [Other Network Constructs to Consideration](../references/ncp-software-reference-guide-v0.7.md#other-network-constructs-to-consideration) |  |
| NSRG041 | Hence, it must be configured to only allow inbound traffic from all tenants to a shared service and the resulting return traffic from the service to the requesting tenant. But all tenant-to-tenant traffic must be blocked. | [Other Network Constructs to Consideration](../references/ncp-software-reference-guide-v0.7.md#other-network-constructs-to-consideration) | `SEC15-01`, `SEC30-01` |
| NSRG042 | Like the Shared Network, the Metadata Network is a very specific shared service to primarily support boot-time configuration of BMs, VMs, and k8s workers. So services like iPXE, cloud-init, DHCP, and kubelet registration would run here. | [Other Network Constructs to Consideration](../references/ncp-software-reference-guide-v0.7.md#other-network-constructs-to-consideration) | `BOOT02-01`, `BOOT02-02`, `CNP05-01`, `CNP05-02` |
| NSRG043 | The NVLink switch operates very much like an Infiniband switch from the perspective of a tenant network. It uses the same construct of a PKEY to map to VPCs. | [Other Network Constructs to Consideration](../references/ncp-software-reference-guide-v0.7.md#other-network-constructs-to-consideration) | `CNP03-01`, `SDN12-01`, `SDN13-01`, `SDN14-01`, `SDN15-01`, `SDN16-01` |
| ↳ SDN12 | NVLink: Create a new partition; verify success response with partition key. |  | `SDN12-01` |
| ↳ SDN13 | NVLink: List partitions; retrieve a specific partition by partition ID |  | `SDN13-01` |
| ↳ SDN14 | NVLink: Delete an empty partition (no instances); retrieve by ID and verify not found. |  | `SDN14-01` |
| ↳ SDN15 | NVLink: Create a partition, create instance in that partition, make sure the instance becomes ready, delete instance, verify GPUs removed from partition. |  | `SDN15-01` |
| ↳ SDN16 | NVLink: Create partition, create 2 instances, verify both share the same nvlink_partition_id and both GPUs are reported for that partition |  | `SDN16-01` |
| NSRG044 | The first, and the recommended path, is to use the switch management-plane service NMX-M to program the PKEY mapping across all of the different NVSwitches for the VPC. | [Other Network Constructs to Consideration](../references/ncp-software-reference-guide-v0.7.md#other-network-constructs-to-consideration) |  |

### Storage Systems and Software Defined Storage (SDS) Layer

| Req ID | Description | Section | Tests |
| :----- | :---------- | :------ | :---- |
| NSRG045 | Persistent provides access to a mix of block, file, and object storage across the network. The SDS is responsible for managing the provisioning, pooling, and scaling of these three types of storage. | [Storage Systems and Software Defined Storage (SDS) Layer](../references/ncp-software-reference-guide-v0.7.md#storage-systems-and-software-defined-storage-sds-layer) | `BMAAS01-01`, `DATASVC01-01`, `HSS10-01` |
| ↳ BMAAS01 | Node attached storage |  | `BMAAS01-01` |
| ↳ DATASVC01 | Verify S3-compatible API access with authenticated endpoints |  | `DATASVC01-01` |
| NSRG046 | Provides the northbound APIs (CreateVolume, DeleteVolume, SetPolicy, etc) | [Storage Systems and Software Defined Storage (SDS) Layer](../references/ncp-software-reference-guide-v0.7.md#storage-systems-and-software-defined-storage-sds-layer) | `DATASVC03-01`, `DATASVC04-01`, `HSS01-01`, `HSS01-02`, `HSS01-03`, `STOR01-01` |
| ↳ STOR01 | Storage: Config/default/access to network provided storage |  | `STOR01-01` |
| ↳ DATASVC03 | Verify volume resizing |  | `DATASVC03-01` |
| ↳ DATASVC04 | Verify persistent block volumes survive instance restarts |  | `DATASVC04-01` |
| NSRG047 | Provides the Policy Engine to enforce quotas, QoS, and security | [Storage Systems and Software Defined Storage (SDS) Layer](../references/ncp-software-reference-guide-v0.7.md#storage-systems-and-software-defined-storage-sds-layer) | `DIR01-01`, `DIR01-02`, `HSS02-01`, `HSS04-01`, `HSS04-02`, `HSS04-03`, `HSS04-04`, `HSS04-05`, `HSS06-01`, `HSS12-01`, `K8S23-07` |
| NSRG048 | Namespace Manager to track the logical view of storage | [Storage Systems and Software Defined Storage (SDS) Layer](../references/ncp-software-reference-guide-v0.7.md#storage-systems-and-software-defined-storage-sds-layer) |  |
| NSRG049 | Detect failures and manage recovery, manage upgrades, etc. | [Storage Systems and Software Defined Storage (SDS) Layer](../references/ncp-software-reference-guide-v0.7.md#storage-systems-and-software-defined-storage-sds-layer) | `HSS05-01` |
| NSRG050 | Beyond SDS controller and cluster orchestrator, there are the actual storage targets (like VAST, WEKA, Lustre, NFS, etc) and potential data plane services (snapshots, data imports, etc). | [Storage Systems and Software Defined Storage (SDS) Layer](../references/ncp-software-reference-guide-v0.7.md#storage-systems-and-software-defined-storage-sds-layer) | `DATASVC02-01`, `DATASVC08-01` |
| ↳ DATASVC02 | Verify volume snapshots |  | `DATASVC02-01` |
| ↳ DATASVC08 | Create a backup of a block volume, delete original, restore from backup, verify data is the same as the original |  | `DATASVC08-01` |

## Container-as-a-Service: Kubernetes

### Container-as-a-Service: Kubernetes

| Req ID | Description | Section | Tests |
| :----- | :---------- | :------ | :---- |
| NSRG051 | Kubernetes is the foundational orchestration layer for both AI training and inference when workloads are packaged as containers (e.g. NVIDIA NIM or custom ML containers). | [Container-as-a-Service: Kubernetes](../references/ncp-software-reference-guide-v0.7.md#container-as-a-service-kubernetes) | `K8S40-01`, `K8S42-01` |
| ↳ K8S40 | K8s Nim Inference |  | `K8S40-01` |
| ↳ K8S42 | K8s Nim Helm |  | `K8S42-01` |

### Kubernetes Usage and Personas in ML/AI

| Req ID | Description | Section | Tests |
| :----- | :---------- | :------ | :---- |
| NSRG052 | Hosting K8s-native control planes that use Custom Resource Definitions (CRDs) for APIs: Operators extend Kubernetes functionality, leveraging CRDs to manage services. | [Kubernetes Usage and Personas in ML/AI](../references/ncp-software-reference-guide-v0.7.md#kubernetes-usage-and-personas-in-mlai) | `K8S21-01` |
| NSRG053 | The overall orchestration should be a dedicated per-tenant k8s clusters or similar use-case appropriate isolation mechanism. | [Kubernetes Usage and Personas in ML/AI](../references/ncp-software-reference-guide-v0.7.md#kubernetes-usage-and-personas-in-mlai) | `K8S26-01` |
| NSRG054 | Observability: Cloud Native tools such as OpenTelemetry and Prometheus are critical for monitoring load, access rates, response latency, and model performance to detect drift and ensure reliability. | [Kubernetes Usage and Personas in ML/AI](../references/ncp-software-reference-guide-v0.7.md#kubernetes-usage-and-personas-in-mlai) | `K8S07-01`, `K8S20-01`, `K8S35-01` |
| ↳ K8S35 | Verify that pod-to-pod L3 traffic flow logs are available and queryable |  | `K8S35-01` |
| NSRG055 | Node health can be monitored in-band by the Node Problem Detector (NPD) and out-of-band by embedded hardware systems management agents. | [Kubernetes Usage and Personas in ML/AI](../references/ncp-software-reference-guide-v0.7.md#kubernetes-usage-and-personas-in-mlai) |  |
| NSRG056 | In the event of a node failure, NVIDIA GPU health and diagnostic tools can be automated to collect information on the underlying hardware. | [Kubernetes Usage and Personas in ML/AI](../references/ncp-software-reference-guide-v0.7.md#kubernetes-usage-and-personas-in-mlai) |  |
| NSRG057 | Security (DevSecOps, immutable infrastructure, and policy-as-code): Containerizing AI models as Open Container Initiative (OCI) artifacts facilitates hosting in registries, enables caching, and allows the application of software supply chain best practices such as artifact signing, validation, attestation, and aligning with immutable infrastructure and DevSecOps principles. | [Kubernetes Usage and Personas in ML/AI](../references/ncp-software-reference-guide-v0.7.md#kubernetes-usage-and-personas-in-mlai) |  |
| NSRG058 | For security at the platform layer, policy enforcement tools like Kyverno ensure containerized workloads run with least privilege. | [Kubernetes Usage and Personas in ML/AI](../references/ncp-software-reference-guide-v0.7.md#kubernetes-usage-and-personas-in-mlai) |  |
| NSRG059 | Abstracts k8s CP nodes such that cloud consumers need only specify the required high-availability and/or scalability for the k8s control plane. | [Kubernetes Usage and Personas in ML/AI](../references/ncp-software-reference-guide-v0.7.md#kubernetes-usage-and-personas-in-mlai) | `K8S11-01`, `K8S27-01`, `K8S41-01` |
| ↳ K8S41 | The control plane should automatically add more capacity when load increases (control-plane autoscaling) |  | `K8S41-01` |
| NSRG060 | Supports k8s version 1.34 or later which enables Dynamic Resource Allocation (DRA) for flexible GPU sharing and allocation, plus support for IMEX in rack-scale GPU clusters. | [Kubernetes Usage and Personas in ML/AI](../references/ncp-software-reference-guide-v0.7.md#kubernetes-usage-and-personas-in-mlai) | `K8S24-01`, `SDN17-01`, `SDN18-01`, `SDN19-01`, `SDN20-01`, `SDN21-01`, `SDN22-01`, `SDN23-01`, `SDN24-01` |
| ↳ SDN17 | IMEX: Assert nvidia-imex and nvidia-imex-ctl packages are installed and nvidia-imex.service unit is registered with systemd. |  | `SDN17-01`, `SDN17-02` |
| ↳ SDN18 | IMEX: Start nvidia-imex via systemctl start nvidia-imex and assert the service reaches active/ready state. |  | `SDN18-01`, `SDN18-02` |
| ↳ SDN19 | IMEX: Stop nvidia-imex via systemctl stop nvidia-imex and assert clean shutdown (other nodes show disabled node status). |  | `SDN19-01`, `SDN19-02` |
| ↳ SDN20 | IMEX: Enable IMEX at boot with systemctl enable nvidia-imex, reboot, and confirm IMEX starts automatically. |  | `SDN20-01` |
| ↳ SDN21 | IMEX: After all nodes start IMEX, query domain state via nvidia-imex-ctl -N and assert state is UP, fully connected matrix |  | `SDN21-01` |
| ↳ SDN22 | IMEX: With IMEX_ENABLE_AUTH_ENCRYPTION=0, form a multi-node domain and assert connectivity without any auth/encryption. |  | `SDN22-01` |
| ↳ SDN23 | IMEX: Enable IMEX_ENABLE_AUTH_ENCRYPTION=1 with SSL_TLS mode, provide valid server/client certs, and assert mutual authentication and encrypted communication. |  | `SDN23-01` |
| ↳ SDN24 | IMEX: Enable GSSAPI/Kerberos mode (GSS_AUTH_ENCRYPT), configure KDC/keytabs, and assert mutual auth + encryption between nodes. |  | `SDN24-01` |
| NSRG061 | Allows cloud consumers to bring their own GPU-optimized node OS or offers to provide one that integrates with other managed services. | [Kubernetes Usage and Personas in ML/AI](../references/ncp-software-reference-guide-v0.7.md#kubernetes-usage-and-personas-in-mlai) |  |
| NSRG062 | Supports managed-node groups and/or cluster node autoscaling such as Karpenter.sh. | [Kubernetes Usage and Personas in ML/AI](../references/ncp-software-reference-guide-v0.7.md#kubernetes-usage-and-personas-in-mlai) | `K8S06-01`, `K8S06-02`, `K8S06-03`, `K8S06-04`, `K8S36-01` |
| ↳ K8S36 | Verify Cluster Autoscaler integration (upstream) |  | `K8S36-01` |
| NSRG063 | Provides industry-standard integration with high-performance storage (CSI) and networking (CNI) optimized for the cloud provider’s storage and network services. | [Kubernetes Usage and Personas in ML/AI](../references/ncp-software-reference-guide-v0.7.md#kubernetes-usage-and-personas-in-mlai) | `HSS03-01`, `HSS03-02`, `HSS03-03`, `HSS03-04`, `HSS03-05`, `HSS03-06`, `HSS03-07`, `HSS03-08`, `HSS10-02`, `K8S22-01`, `K8S23-01`, `K8S23-02`, `K8S23-03`, `K8S23-04`, `K8S23-05`, `K8S23-06`, `K8S23-08`, `K8S23-09`, `SDN29-01`, `SDN29-02`, `SDN29-03`, `SDN29-04`, `SDN29-05` |
| ↳ SDN29 | Network Operator validation through Kubernetes Launch Kit |  | `SDN29-01`, `SDN29-02`, `SDN29-03`, `SDN29-04`, `SDN29-05` |
| NSRG064 | Supports topology discovery for k8s worker nodes in rail-aligned clusters. This enables topology-aware gang-scheduling for distributed training and disaggregated inference workloads. | [Kubernetes Usage and Personas in ML/AI](../references/ncp-software-reference-guide-v0.7.md#kubernetes-usage-and-personas-in-mlai) | `K8S33-01`, `NET01-01` |
| ↳ K8S33 | K8s Nccl |  | `K8S33-01` |
| NSRG065 | Complies with CNCF certification for K8s distribution | [Kubernetes Usage and Personas in ML/AI](../references/ncp-software-reference-guide-v0.7.md#kubernetes-usage-and-personas-in-mlai) | `K8S01-01` |

### K8s-Native ML/AI Frameworks and Tools

| Req ID | Description | Section | Tests |
| :----- | :---------- | :------ | :---- |
| NSRG066 | It implements individual microservices for each stage of the ML lifecycle, using components like the Kubeflow Training Operator for distributed training, and k8s-native Dynamo for model serving. | [K8s-Native ML/AI Frameworks and Tools](../references/ncp-software-reference-guide-v0.7.md#k8s-native-mlai-frameworks-and-tools) |  |

### Kubernetes Architecture for ML/AI

| Req ID | Description | Section | Tests |
| :----- | :---------- | :------ | :---- |
| NSRG067 | Kubernetes manages the allocation of GPUs (with RoCE NICs) that require virtualization support, drivers, and sharing capabilities. | [Kubernetes Architecture for ML/AI](../references/ncp-software-reference-guide-v0.7.md#kubernetes-architecture-for-mlai) | `K8S25-01`, `K8S25-02`, `K8S43-01`, `K8S43-03`, `K8S43-04`, `K8S43-07`, `K8S43-08`, `K8S43-09` |
| ↳ K8S43 | GPU Operator self-certification |  | `K8S43-01`, `K8S43-02`, `K8S43-03`, `K8S43-04`, `K8S43-05`, `K8S43-06`, `K8S43-07`, `K8S43-08`, `K8S43-09` |
| NSRG068 | NVIDIA technologies such as Multi-Instance GPU (MIG) and Multi-Process Service (MPS) further enhance GPU utilization by partitioning a single physical GPU into independent instances thus allowing efficient sharing of resources. | [Kubernetes Architecture for ML/AI](../references/ncp-software-reference-guide-v0.7.md#kubernetes-architecture-for-mlai) | `K8S43-02`, `K8S43-05`, `K8S43-06` |
| ↳ K8S43 | GPU Operator self-certification |  | `K8S43-01`, `K8S43-02`, `K8S43-03`, `K8S43-04`, `K8S43-05`, `K8S43-06`, `K8S43-07`, `K8S43-08`, `K8S43-09` |
| NSRG069 | The Kubernetes scheduler is evolving to better support GPU sharing and multi-tenancy, with APIs for remote (non node-local) resources such as Multi-Node NVLink accessed IMEX. | [Kubernetes Architecture for ML/AI](../references/ncp-software-reference-guide-v0.7.md#kubernetes-architecture-for-mlai) | `SDN17-02`, `SDN18-02`, `SDN19-02`, `SDN25-01`, `SDN26-01`, `SDN27-01` |
| ↳ SDN17 | IMEX: Assert nvidia-imex and nvidia-imex-ctl packages are installed and nvidia-imex.service unit is registered with systemd. |  | `SDN17-01`, `SDN17-02` |
| ↳ SDN18 | IMEX: Start nvidia-imex via systemctl start nvidia-imex and assert the service reaches active/ready state. |  | `SDN18-01`, `SDN18-02` |
| ↳ SDN19 | IMEX: Stop nvidia-imex via systemctl stop nvidia-imex and assert clean shutdown (other nodes show disabled node status). |  | `SDN19-01`, `SDN19-02` |
| ↳ SDN25 | IMEX: IMEX/K8s: Submit a workload requesting a ComputeDomain; assert ComputeDomain pods are created on each allocated node. |  | `SDN25-01` |
| ↳ SDN26 | IMEX: From workload pods in a ComputeDomain run nvbandwidth-test-job |  | `SDN26-01` |
| ↳ SDN27 | IMEX: After workload completes, assert ComputeDomain and associated IMEX resources are cleaned up. |  | `SDN27-01` |
| NSRG070 | High bandwidth and low latency networking is crucial for data transfer and model synchronization during distributed training. Kubernetes Container Storage and Network interfaces offer standard interfaces to abstract integration. | [Kubernetes Architecture for ML/AI](../references/ncp-software-reference-guide-v0.7.md#kubernetes-architecture-for-mlai) |  |

## AI Platform-as-a-Service

### AI Platform-as-a-Service

| Req ID | Description | Section | Tests |
| :----- | :---------- | :------ | :---- |
| NSRG071 | There are many examples, like Amazon Sagemaker, Redhat Inference Server, NVIDIA NIMs and NEMO, Skypilot, SLURM (and Slinky), Run:AI and more. | [AI Platform-as-a-Service](../references/ncp-software-reference-guide-v0.7.md#ai-platform-as-a-service) | `BMAAS10-01`, `VMAAS12-01` |
| ↳ BMAAS10 | Nim Inference jobs (Bare Metal) |  | `BMAAS10-01` |
| ↳ VMAAS12 | Nim Inference jobs (VM) |  | `VMAAS12-01` |

## Telemetry & Observability

### Telemetry & Observability

| Req ID | Description | Section | Tests |
| :----- | :---------- | :------ | :---- |
| NSRG072 | This information is harvested across the AI data center and is normalized and correlated through an OpenTelemetry (OTel) pipeline before they follow a hot path (operational) observability backend and a cold path (analytical) observability backend. | [Telemetry & Observability](../references/ncp-software-reference-guide-v0.7.md#telemetry--observability) | `OBS01-01` |
| ↳ OBS01 | Validate that an OTel endpoint is provided and some data can be pulled from it |  | `OBS01-01` |
| NSRG073 | Correlation is critical (via timestamps, resource IDs, Trace IDs) in order to relate the different signals to each other and to accurately relate it to a tenant or a service. | [Telemetry & Observability](../references/ncp-software-reference-guide-v0.7.md#telemetry--observability) |  |

### Data Generation and Node Collection Layer

| Req ID | Description | Section | Tests |
| :----- | :---------- | :------ | :---- |
| NSRG074 | Applications write to stdout and the underlying runtimes collect (e.g. systemd-journald or K8s Container Runtime Interface or CRI). Other system metrics - such as GPU telemetry - are gathered by node agents like DCGM Exporter. | [Data Generation and Node Collection Layer](../references/ncp-software-reference-guide-v0.7.md#data-generation-and-node-collection-layer) | `OBS03-01`, `OBS18-01`, `TELEM07-01` |
| ↳ OBS03 | Logging information from instances |  | `OBS03-01` |
| ↳ OBS18 | Verify host syslogs are available |  | `OBS18-01` |
| ↳ TELEM07 | Verify NVLink metrics are available from the GPU perspective (per-link counters, bandwidth utilization) |  | `TELEM07-01` |
| NSRG075 | Network Infrastructure: All of the different networking equipment expose telemetry via gNMI or OpenConfig. These signals capture fabric health, congestion, utilization and others key to operating training or inference workloads. | [Data Generation and Node Collection Layer](../references/ncp-software-reference-guide-v0.7.md#data-generation-and-node-collection-layer) | `OBS06-01`, `OBS07-01`, `OBS08-01`, `OBS10-01`, `OBS14-01`, `OBS15-01`, `OBS16-01`, `SDN09-01`, `SDN09-02` |
| ↳ OBS06 | Verify telemetry is available for North-South (front-end) network |  | `OBS06-01` |
| ↳ OBS07 | Verify telemetry is available for East-West (back-end / GPU interconnect) network |  | `OBS07-01` |
| ↳ OBS08 | Verify telemetry is available for Management network |  | `OBS08-01` |
| ↳ OBS10 | Verify telemetry is available for Host network (NIC-level) |  | `OBS10-01` |
| ↳ OBS14 | Verify general switch logs are available |  | `OBS14-01` |
| ↳ OBS15 | Verify switch syslogs are available |  | `OBS15-01` |
| ↳ OBS16 | Verify switch kernel logs are available |  | `OBS16-01` |

### Ingestion and Processing Layer

| Req ID | Description | Section | Tests |
| :----- | :---------- | :------ | :---- |
| NSRG076 | The OTEL Agent running at the node forwards the normalized telemetry to the OTEL Collector Gateway. | [Ingestion and Processing Layer](../references/ncp-software-reference-guide-v0.7.md#ingestion-and-processing-layer) | `OBS05-01` |
| ↳ OBS05 | Verify telemetry latency is no longer than 120 seconds |  | `OBS05-01` |

### Hot Path: Operational Observability

| Req ID | Description | Section | Tests |
| :----- | :---------- | :------ | :---- |
| NSRG077 | The hot path supports real-time monitoring, incident response, and operational dashboards. | [Hot Path: Operational Observability](../references/ncp-software-reference-guide-v0.7.md#hot-path-operational-observability) |  |
| NSRG078 | Hot-path data is typically retained for 1–2 weeks, optimized for high-performance queries, alerting, and fast troubleshooting. | [Hot Path: Operational Observability](../references/ncp-software-reference-guide-v0.7.md#hot-path-operational-observability) | `OBS04-01` |
| ↳ OBS04 | Alerts can be issued by the system in case of problems |  | `OBS04-01` |

### Observability Principles

| Req ID | Description | Section | Tests |
| :----- | :---------- | :------ | :---- |
| NSRG079 | Identify which information to share from the IOD to the TD to help tenants debug | [Observability Principles](../references/ncp-software-reference-guide-v0.7.md#observability-principles) |  |
| NSRG080 | Hardware and infrastructure telemetry form the universal observability baseline across all NCP deployment models. | [Observability Principles](../references/ncp-software-reference-guide-v0.7.md#observability-principles) | `OBS11-01` |
| ↳ OBS11 | Verify Fabric Manager logs are available (where applicable) |  | `OBS11-01` |

### Service Model Reality

| Req ID | Description | Section | Tests |
| :----- | :---------- | :------ | :---- |
| NSRG081 | Network Telemetry (visible in: HWaaS, BMaaS, VMaaS, K8s-aaS, PaaS) | [Service Model Reality](../references/ncp-software-reference-guide-v0.7.md#service-model-reality) | `OBS19-01` |
| ↳ OBS19 | Verify VPC Flow logs (all ingress/egress traffic) are available |  | `OBS19-01` |
| NSRG082 | Service control plane telemetry (visible in: HWaaS, BMaaS, VMaaS, K8s-aaS, PaaS) | [Service Model Reality](../references/ncp-software-reference-guide-v0.7.md#service-model-reality) | `OBS02-01` |
| ↳ OBS02 | Logging information about the control plane is available |  | `OBS02-01` |
| NSRG083 | Storage backend telemetry (visible in: HWaaS, BMaaS, VMaaS, K8s-aaS, PaaS) | [Service Model Reality](../references/ncp-software-reference-guide-v0.7.md#service-model-reality) | `TELEM05-01`, `TELEM06-01` |
| ↳ TELEM05 | Verify storage resource capacity metrics are available (used/free/total) |  | `TELEM05-01` |
| ↳ TELEM06 | Verify storage performance metrics are available (bandwidth, IOPS, latency) |  | `TELEM06-01` |
| NSRG084 | System Event Logs (SEL) (visible in: HWaaS, BMaaS, VMaaS, K8s-aaS, PaaS) | [Service Model Reality](../references/ncp-software-reference-guide-v0.7.md#service-model-reality) | `OBS17-01` |
| ↳ OBS17 | Verify BMC SEL logs are available |  | `OBS17-01` |
| NSRG085 | BMC/Redfish/IPMI Telemetry (visible in: HWaaS, BMaaS, VMaaS, K8s-aaS, PaaS) | [Service Model Reality](../references/ncp-software-reference-guide-v0.7.md#service-model-reality) | `TELEM04-01` |
| ↳ TELEM04 | Verify BMC/Redfish telemetry is accessible via API for GPU metrics not available from the host OS |  | `TELEM04-01` |
| NSRG086 | Hypervisor/host telemetry (visible in: VMaaS; K8s-aaS and PaaS if running on a VM) | [Service Model Reality](../references/ncp-software-reference-guide-v0.7.md#service-model-reality) |  |
| NSRG087 | GPU telemetry (visible in: K8s-aaS, PaaS) | [Service Model Reality](../references/ncp-software-reference-guide-v0.7.md#service-model-reality) |  |

### Telemetry & Logs Common Use Cases

| Req ID | Description | Section | Tests |
| :----- | :---------- | :------ | :---- |
| NSRG088 | VMaaS: Kernel logs | [Telemetry & Logs Common Use Cases](../references/ncp-software-reference-guide-v0.7.md#telemetry--logs-common-use-cases) |  |

### What Good Looks Like

| Req ID | Description | Section | Tests |
| :----- | :---------- | :------ | :---- |
| NSRG089 | Hardware failures can be diagnosed from collected telemetry | [What Good Looks Like](../references/ncp-software-reference-guide-v0.7.md#what-good-looks-like) | `BFX03-01`, `BFX03-03` |
| NSRG090 | Logs persist beyond node lifecycle events | [What Good Looks Like](../references/ncp-software-reference-guide-v0.7.md#what-good-looks-like) |  |

## Break-Fix Architecture

### Break-Fix Architecture

| Req ID | Description | Section | Tests |
| :----- | :---------- | :------ | :---- |
| NSRG091 | Ensure healthy cluster hand-off from cloud provider to tenant | [Break-Fix Architecture](../references/ncp-software-reference-guide-v0.7.md#break-fix-architecture) |  |

### Break Fix

| Req ID | Description | Section | Tests |
| :----- | :---------- | :------ | :---- |
| NSRG092 | Continuous in-band Node Health Checks: This requires the tenant to run a set of health checks on a regular heart beat to inform the break-fix system on the overall health of each note. | [Break Fix](../references/ncp-software-reference-guide-v0.7.md#break-fix) |  |
| NSRG093 | Many issues can be handled without removing the node from circulation, such as doing a PCIe GPU reset. | [Break Fix](../references/ncp-software-reference-guide-v0.7.md#break-fix) | `BFX01-01` |
| NSRG094 | Node Return: If the node health checks identify an issue that cannot be remediated while in the tenant's possession, the tenant must agree to return the node to the IOD domain for further action. | [Break Fix](../references/ncp-software-reference-guide-v0.7.md#break-fix) |  |
| NSRG095 | Initial Node Validation: A key principle is to make sure that the IaaS service always delivers a known-good-node to the tenant upon initial vending. | [Break Fix](../references/ncp-software-reference-guide-v0.7.md#break-fix) | `BMAAS08-01` |
| ↳ BMAAS08 | Verify NVIDIA hardware |  | `BMAAS08-01` |
| NSRG096 | Some examples of offline checks to the platform or data lake could be BMC query for node thermals, DPU heartbeat, and log file monitoring to find indications of issues. | [Break Fix](../references/ncp-software-reference-guide-v0.7.md#break-fix) | `BMAAS05-01`, `STG04-01` |
| ↳ BMAAS05 | Check the health and status of the DPU on instantiation |  | `BMAAS05-01` |
| NSRG097 | Node Remediation: When a node issue is identified by any mechanism, process the node (in as automated a way as possible) to remove the node from circulation, get it health, and put back into circulation | [Break Fix](../references/ncp-software-reference-guide-v0.7.md#break-fix) | `BFX01-04` |

### Node Level Health Checks

| Req ID | Description | Section | Tests |
| :----- | :---------- | :------ | :---- |
| NSRG098 | For the NCP Software Reference Guide architecture, no specific tool integration is assumed, but it is assumed that NVIDIA’s Data Center GPU Manager (DCGM) entity is used. | [Node Level Health Checks](../references/ncp-software-reference-guide-v0.7.md#node-level-health-checks) | `BFX04-01`, `BMAAS09-01`, `SLURM07-01`, `VMAAS11-01` |
| ↳ BMAAS09 | GPU Stress workload (Bare Metal) |  | `BMAAS09-01` |
| ↳ VMAAS11 | GPU Stress workload (VM) |  | `VMAAS11-01` |
| ↳ BFX04 | Check that GPUd or Sentinel is running |  | `BFX04-01` |
| ↳ SLURM07 | SlurmGpuStressWorkload |  | `SLURM07-01` |
| NSRG099 | As health issues are detected, the health check entities will report back to the break-fix control plane to take action. | [Node Level Health Checks](../references/ncp-software-reference-guide-v0.7.md#node-level-health-checks) | `BFX06-01` |
| ↳ BFX06 | Verify that Tenants can be notified, by some communication system, of immediate node failure |  | `BFX06-01` |

## Performance Requirements

### Performance Requirements

| Req ID | Description | Section | Tests |
| :----- | :---------- | :------ | :---- |
| NSRG100 | To meet the performance demands of multi-node AI workloads, it is important that the workload have native access to networking, GPUs and storage. This is regardless of whether operating as Bare Metal, K8s on Linux, or within a VM. | [Performance Requirements](../references/ncp-software-reference-guide-v0.7.md#performance-requirements) | `BMAAS11-01`, `BMAAS12-01`, `SLURM08-01`, `VMAAS13-01` |
| ↳ BMAAS11 | NCCL tests |  | `BMAAS11-01` |
| ↳ BMAAS12 | Training workload test |  | `BMAAS12-01` |
| ↳ VMAAS13 | Run NCCL tests |  | `VMAAS13-01` |
| ↳ SLURM08 | SlurmNcclMultiNodeWorkload |  | `SLURM08-01` |

### Virtual Machine Networking

| Req ID | Description | Section | Tests |
| :----- | :---------- | :------ | :---- |
| NSRG101 | When running containers or VMs, it is imperative that the operator connect a fully provisioned SRIOV virtual NIC into either the container or the VM. | [Virtual Machine Networking](../references/ncp-software-reference-guide-v0.7.md#virtual-machine-networking) |  |
| NSRG102 | Second, the VMaaS orchestrator should be topology-aware, so that it can land jobs in such a way to optimize connectivity for things like collectives. | [Virtual Machine Networking](../references/ncp-software-reference-guide-v0.7.md#virtual-machine-networking) | `VMAAS09-01` |
| ↳ VMAAS09 | Check that vCPU pinning is set correctly, PCI bus is configured correctly |  | `VMAAS09-01` |

### Virtualizing a GPU

| Req ID | Description | Section | Tests |
| :----- | :---------- | :------ | :---- |
| NSRG103 | Similar to the networking function, it is critical to give the VM or container direct access to the GPU hardware in order to get optimized AI performance. | [Virtualizing a GPU](../references/ncp-software-reference-guide-v0.7.md#virtualizing-a-gpu) | `VMAAS06-01`, `VMAAS07-01`, `VMAAS08-01`, `VMAAS10-01` |
| ↳ VMAAS06 | Check that the GPU is visible and accessible from the VM |  | `VMAAS06-01` |
| ↳ VMAAS07 | Check that the correct Linux Kernel, libvirt, sbios, and NVIDIA drivers are installed |  | `VMAAS07-01` |
| ↳ VMAAS08 | Check that vEGM is configured correctly |  | `VMAAS08-01` |
| ↳ VMAAS10 | TODO: More things from the "NVIDIA Grace I/O Virtualization Guide" |  | `VMAAS10-01` |
| NSRG104 | For most cases, the primary method will be to allocate a full GPU to a VM, and that VM will decide how to expose it to any containers within. | [Virtualizing a GPU](../references/ncp-software-reference-guide-v0.7.md#virtualizing-a-gpu) |  |

### Virtual Storage

| Req ID | Description | Section | Tests |
| :----- | :---------- | :------ | :---- |
| NSRG105 | To support this, the NVMe drive (or possibly a partition) should be exposed as a local volume such as /dev/nvme01. | [Virtual Storage](../references/ncp-software-reference-guide-v0.7.md#virtual-storage) | `BMAAS02-01` |
| ↳ BMAAS02 | Storage: Config/default/access to local NVME drives |  | `BMAAS02-01` |
| NSRG106 | When exposing the high performance storage as a file system, the storage path must be exposed to the user. | [Virtual Storage](../references/ncp-software-reference-guide-v0.7.md#virtual-storage) | `DIR02-01`, `HSS11-01`, `HSS11-04` |
| NSRG107 | A low performance file system or boot drive path can be exposed using standard K8s CSI mechanisms. | [Virtual Storage](../references/ncp-software-reference-guide-v0.7.md#virtual-storage) |  |

## Isolation and Security

### Workload Isolation

| Req ID | Description | Section | Tests |
| :----- | :---------- | :------ | :---- |
| NSRG108 | In all scenarios, it is assumed that each tenant has a fully provisioned Virtual Private Cloud to create a tenant overlay network utilized only by that tenant. | [Workload Isolation](../references/ncp-software-reference-guide-v0.7.md#workload-isolation) |  |
| NSRG109 | NVIDIA recommends configuring protective measures in the hypervisor to safeguard against hostile or noisy neighbors interfering with physical resources such as GPU, CPU, memory, and network, as well as logical resources such as storage and IP space. | [Workload Isolation](../references/ncp-software-reference-guide-v0.7.md#workload-isolation) | `VMAAS03-01` |
| ↳ VMAAS03 | Noisy Neighbor CPU/GPU tests |  | `VMAAS03-01` |
| NSRG110 | Specifically, for a service like the k8s control plane, it is recommended that there is a unique control plane running per tenant. | [Workload Isolation](../references/ncp-software-reference-guide-v0.7.md#workload-isolation) | `K8S14-01` |
| NSRG111 | This includes wiping memory, making sure all firmware across all devices is in a known good state, and “erasing” the local ephemeral drive data. | [Workload Isolation](../references/ncp-software-reference-guide-v0.7.md#workload-isolation) | `SEC21-04`, `SEC21-05`, `SEC21-06` |

### Boot and Attestation

| Req ID | Description | Section | Tests |
| :----- | :---------- | :------ | :---- |
| NSRG112 | The cloud operator should take a zero-trust approach on the infrastructure, and implement a secure and measured boot solution that can attest to its state. | [Boot and Attestation](../references/ncp-software-reference-guide-v0.7.md#boot-and-attestation) |  |
| NSRG113 | This process should apply to every processor running an OS in the data center. This includes BMCs, DPUs, and Host Processors (x86 or ARM). | [Boot and Attestation](../references/ncp-software-reference-guide-v0.7.md#boot-and-attestation) |  |

### Secure Boot

| Req ID | Description | Section | Tests |
| :----- | :---------- | :------ | :---- |
| NSRG114 | Secure Boot is the process that guarantees that privileged software that is loaded has been signed by a trusted vendor or operator. | [Secure Boot](../references/ncp-software-reference-guide-v0.7.md#secure-boot) | `CNP09-02` |

### Measured Boot

| Req ID | Description | Section | Tests |
| :----- | :---------- | :------ | :---- |
| NSRG115 | This is created by not only validating the signatures at each stage shown above, but also by generating a hash - called a digest - of the entire binary image being loaded and storing (extending) that digest into a platform component called a TPM, or Trusted Platform Module. | [Measured Boot](../references/ncp-software-reference-guide-v0.7.md#measured-boot) | `SEC22-02`, `SEC22-03` |

### Remote Attestation

| Req ID | Description | Section | Tests |
| :----- | :---------- | :------ | :---- |
| NSRG116 | The process of validating that the correct software was loaded is called remote attestation. | [Remote Attestation](../references/ncp-software-reference-guide-v0.7.md#remote-attestation) | `ATTEST01-01` |
| ↳ ATTEST01 | Check that OS is approved |  | `ATTEST01-01` |
| NSRG117 | This includes a challenge value called a nonce to be sure the response is not spoofed. | [Remote Attestation](../references/ncp-software-reference-guide-v0.7.md#remote-attestation) | `SEC22-01` |

### Shared Responsibility Model

| Req ID | Description | Section | Tests |
| :----- | :---------- | :------ | :---- |
| NSRG118 | They are ultimately responsible for maintaining strict tenant isolation and preventing cross-tenant data leakage. | [Shared Responsibility Model](../references/ncp-software-reference-guide-v0.7.md#shared-responsibility-model) | `SEC04-03`, `SEC11-01` |
| NSRG119 | The tenant admin, referenced below as simply the tenant, is responsible for making sure that all of the machines and services the tenant is consuming are accessed by the tenant users that are privileged to each type of service. | [Shared Responsibility Model](../references/ncp-software-reference-guide-v0.7.md#shared-responsibility-model) | `SEC04-01`, `SEC04-02` |

## Not in the guide

Sub-requirements with no matching guide statement.

| Req ID | Description | Reference Mapping | Tests |
| :----- | :---------- | :---------------- | :---- |
| AUTH03 | Access other components via a specified key as possible (SOL, Network devices) | NSRG: Compute Service (serial console / SMN) | `AUTH03-01` |
| CP04 | Control Plane can be upgraded (measure impact) | NSRG: Cloud Control Plane | `CP04-01` |
| BMAAS04 | DEPRECATED: A node can be reinstalled from its configured stock operating system | NSRG: Compute Service (Machine Lifecycle Manager) | `BMAAS04-01` |
| VMAAS02 | DEPRECATED: A node can be reinstalled from its configured stock operating system | NSRG: Compute Service (VM Control Plane) | `VMAAS02-01` |
| SDN28 | Redundant Gateways | NSRG: SDN Layer | `SDN28-01` |
| META01 | TODO | NSRG: Creating VPCs (Metadata Network) | `META01-01` |
| LB01 | CRUD a load balancer | NSRG: SDN Layer | `LB01-01` |
| LB02 | Verify that traffic is distributed across multiple nodes | NSRG: SDN Layer | `LB02-01` |
| LB03 | Verify that nodes can be marked as down or up (for rolling deployments/etc) | NSRG: SDN Layer | `LB03-01` |
| LB04 | Verify that no traffic is dropped during outages | NSRG: SDN Layer | `LB04-01` |
| BFX05 | Verify that Tenants can be notified, by some communication system, of planned future node maintenance | NSRG: Break-Fix Architecture | `BFX05-01` |
| DATASVC05 | Create a managed cache instance, write a key-value pair, read it back, verify data integrity | NSRG: Other Workloads/Native Applications | `DATASVC05-01` |
| DATASVC06 | Create a vector store, insert an embedding, perform similarity search, verify result | NSRG: Other Workloads/Native Applications | `DATASVC06-01` |
| DATASVC07 | Create a managed SQL database, create a table, insert/query data, verify results | NSRG: Other Workloads/Native Applications | `DATASVC07-01` |
| DATASVC09 | Push a model artifact with a version tag, retrieve by version, verify it matches (prefer a smaller reference model) | NSRG: K8s-Native ML/AI Frameworks / CaaS (OCI registries) | `DATASVC09-01` |
| POWER01 | TODO | NSRG: Operator View / Compute Service (power states) | `POWER01-01` |
| APIGW01 | TODO | NSRG: AI Platform-as-a-Service / Host API Gateway | `APIGW01-01` |
| AICP01 | TODO | NSRG: AI Platform-as-a-Service (Lepton/Run:ai/NVCF) | `AICP01-01` |
| WEBUI01 | TODO | NSRG: Cloud Control Plane (UI) | `WEBUI01-01` |
| TELEM01 | TODO | NSRG: Telemetry & Observability (Cold Path / Data Lake) | `TELEM01-01` |
| BENCH01 | NVMesh checks? | NSRG: Performance Requirements / Exemplar | `BENCH01-01` |
| BENCH02 | IPv4 and IPv6 checks? | NSRG: Networking | `BENCH02-01` |
