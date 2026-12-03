# NCP Software Reference Guide

Version 0.7

# Table of Contents

- [Introduction](#introduction)
- [Data Center Architecture](#data-center-architecture)
  - [NVLink 72 Domain](#nvlink-72-domain)
    - [GPU Compute Node](#gpu-compute-node)
    - [Networking](#networking)
    - [GPU Compute Rack](#gpu-compute-rack)
  - [Storage](#storage)
  - [Data Center View](#data-center-view)
- [NCP Software Reference Guide Introduction](#ncp-software-reference-guide-introduction)
  - [Tenant Compute View](#tenant-compute-view)
  - [Operator View](#operator-view)
- [NCP Software Reference Guide](#ncp-software-reference-guide-1)
  - [Infrastructure-as-a-Service Architecture](#infrastructure-as-a-service-architecture)
    - [Introduction](#introduction-1)
    - [IaaS Architecture](#iaas-architecture)
    - [Cloud Control Plane (CCP)](#cloud-control-plane-ccp)
    - [Compute Service](#compute-service)
    - [Software Defined Network (SDN) Layer](#software-defined-network-sdn-layer)
      - [Creating VPCs](#creating-vpcs)
      - [Other Network Constructs to Consideration](#other-network-constructs-to-consideration)
    - [Storage Systems and Software Defined Storage (SDS) Layer](#storage-systems-and-software-defined-storage-sds-layer)
  - [Container-as-a-Service: Kubernetes](#container-as-a-service-kubernetes)
    - [Kubernetes Usage and Personas in ML/AI](#kubernetes-usage-and-personas-in-mlai)
    - [K8s-Native ML/AI Frameworks and Tools](#k8s-native-mlai-frameworks-and-tools)
    - [Kubernetes Architecture for ML/AI](#kubernetes-architecture-for-mlai)
  - [AI Platform-as-a-Service](#ai-platform-as-a-service)
- [Telemetry & Observability](#telemetry--observability)
  - [Reference Architecture](#reference-architecture)
  - [Data Generation and Node Collection Layer](#data-generation-and-node-collection-layer)
  - [Ingestion and Processing Layer](#ingestion-and-processing-layer)
  - [Storage and Analysis Backend(s)](#storage-and-analysis-backends)
    - [Hot Path: Operational Observability](#hot-path-operational-observability)
    - [Cold Path: Long-Term Analytics](#cold-path-long-term-analytics)
  - [Key Benefits](#key-benefits)
  - [Observability Principles](#observability-principles)
  - [Service Model Reality](#service-model-reality)
  - [Telemetry & Logs Common Use Cases](#telemetry--logs-common-use-cases)
    - [Telemetry Correlation and Labeling](#telemetry-correlation-and-labeling)
  - [Incident Investigation Readiness](#incident-investigation-readiness)
    - [Which node failed?](#which-node-failed)
    - [Which GPU was impacted?](#which-gpu-was-impacted)
    - [What error occurred?](#what-error-occurred)
    - [When did the issue start?](#when-did-the-issue-start)
    - [What else was affected?](#what-else-was-affected)
    - [Common Observability Gaps](#common-observability-gaps)
    - [What Good Looks Like](#what-good-looks-like)
- [Break-Fix Architecture](#break-fix-architecture)
  - [Break-Fix Overview](#break-fix-overview)
  - [Break Fix](#break-fix)
    - [Node Level Health Checks](#node-level-health-checks)
  - [NCP Software Reference Architecture Recap](#ncp-software-reference-architecture-recap)
- [Performance Requirements](#performance-requirements)
  - [Virtual Machine Networking](#virtual-machine-networking)
  - [Virtualizing a GPU](#virtualizing-a-gpu)
  - [Virtual Storage](#virtual-storage)
- [Isolation and Security](#isolation-and-security)
  - [Workload Isolation](#workload-isolation)
  - [Boot and Attestation](#boot-and-attestation)
    - [Secure Boot](#secure-boot)
    - [Measured Boot](#measured-boot)
    - [Remote Attestation](#remote-attestation)
  - [Shared Responsibility Model](#shared-responsibility-model)

# Introduction

This document outlines a software architecture (called the NCP Software Reference Guide) intended to help NVIDIA Cloud Partners (NCPs) - sometimes called operators -  build a performant, cost-effective, multi-tenant infrastructure stack for large scale AI training and inference workloads.  It is intended to provide NCPs and ISVs with a Northstar definition that will best serve AI practitioners and cloud operators alike.

The NCP Software Reference Guide (NSRG) is focused on providing a modern stack that meets the evolving needs of AI infrastructure. Up until recently, Cloud AI workloads have been focused on model training.  One of the simplest and most robust solutions for supporting this has been with Slurm, and this remains a key technology for ongoing large-scale training jobs.  Recently, the increasing importance of inference workloads and the desire to have a more fungible set of compute resources that can satisfy multi-tenant training and inference dynamically, has strengthened the need for a cloud-native approach.  Thus, this document will describe how to build such a solution that enables Kubernetes and modern AI Platform-as-a-Service (PaaS) solutions like the DGX Cloud Lepton AI Platform. Lepton, while just one of many possible AI platforms, is an AI platform for developing, orchestrating, and running cloud-native AI training and inference workloads.

Specifically, the NCP Software Reference Guide describes an overview of an “infrastructure-native” architecture that is desired for world-class AI infrastructure. This term refers to a CSP-like (Cloud Service Provider) elastic cloud environment where compute, networking and storage resources are allocated in an on-demand model and not statically allocated.

The NCP Software Reference Guide leverages NVIDIA’s domain expertise to optimize the overall cloud experience for AI training and inference workloads by providing a framework designed to utilize and secure the infrastructure effectively. NVIDIA recommends that NVIDIA Cloud Partners work with their preferred Independent Software Vendors (ISVs), internally built and open source tools to implement a variant of the NCP Software Reference Guide, per their requirements to differentiate for their cloud customers, by providing a high performance, flexible and secure solution as outlined in this reference architecture.

# Data Center Architecture

The NCP Software Reference Guide is built on the assumption that the NCP data center is based closely, with minimal deviation, on the NCP Hardware RA (HWRA). This assumption holds for all versions of the NCP Software Reference Guide.

## NVLink 72 Domain

### GPU Compute Node

The contents of each Compute Tray, built into [NVIDIA’s MGX](https://www.nvidia.com/en-us/data-center/products/mgx/)™ Open Compute Platform (OCP) standard rack, is described below.

| Feature | GB200 | GB300 |
| :---- | ----- | ----- |
| General Purpose Processor | 2 x Grace ARM CPU<br>72 ARM Neoverse V2 / socket<br>Up to 1 TB LPDDR5 |  |
| GPU | 4 x B200 Blackwell GPUs<br>w/ aggregate of 720GB HBM3 | 4 x B300 Blackwell Ultra GPUs<br>w/ aggregate 1.152TB HBM3e |
| Local Storage | Up to 8 x NVMe data drives +<br>1 x NVMe boot drive |  |
| TAN Network Connectivity (aka N/S) | 2 x 400GbE BF3<br>Each configured as 2x200GbE | 1 x 400GbE BF3<br>configured as 2x400GbE<br>(max BW ~400Gb/s) |
| CIN Network<br>(aka E/W) | 4 x 400Gb CX7<br>Configurable to IB or Ethernet | 4 x 800Gb CX8<br>Configurable to IB or Ethernet |
| SMN Network | 1 x 1GbE | 1 x 1GbE |

### Networking

There are four unique networks within the NVIDIA NCP HWRA data center.

* TAN - Tenant Access Network: also known as North/South or Front End, this is the primary networking to interconnect all parts of the data center, with storage being the primary consumer.
* SMN - Secure Management Network: This out-of-band management network provides a secure and high reliability network to configure and manage the entire data center.
* CIN - (GPU) Cluster Interconnect Network. Also known as East/West or Scale Out. This is the network used to interconnect all of the GPU NVL72 racks for GPU to GPU communication.
* NVLink - Also known as scale up, this is the high bandwidth domain within a single rack providing local GPU to GPU communication. One domain per GPU rack.

There are a lot of details around the network that are best found through exploration of the hardware RA. Note that the TAN and SMN are always Ethernet, the CIN can be configured as either Ethernet or Infiniband, and NVLink is a proprietary NVIDIA standard.

### GPU Compute Rack

The GB200 and GB300 racks are very similar, consisting of:

* 18 Compute Trays
* 8 NVL72 NVLink Switch Trays
* Plus infrastructure (power shelves, stiffeners, etc)

> *Image removed from this copy: GPU compute rack.*

## Storage

Storage is something that is very important in AI but also something that can be done in many different ways. Different applications prefer different types of storage (high speed file system vs object) and have different bandwidth requirements. Different NCPs may want to deliver storage in different ways (3rd party commercial solutions, open source, proprietary). Likewise, the Storage bandwidth (BW) per GPU is highly variable based on workload, model, and performance requirements.

The NCP hardware RA presumes the presence of a file storage cluster and an optional object storage cluster. The NVIDIA DGX Cloud hardware design supplements have defined the requirements for 24 drive machines that have been specified to be able to run a variety of different storage solutions, including AI-targeted offerings from companies like WEKA, VAST, DDN, and others. These systems can deliver a mix of block, high-speed file, and object storage.

The NCP Software Reference Guide assumes most infrastructure providers will provide access to remote block, high speed file system, and object storage as there are well known uses for all three across a variety of AI workloads. Additionally, there are key use cases for locale NVMe drives such as ephemeral logs or k8s image caches. Each NCP should decide their specific offering based on their individual requirements.

## Data Center View

Pulling it all together, the full data center can be pictured as seen below:

> *Image removed from this copy: Data center view.*

The NCP Hardware Architecture supports 1 to 64 GPU PODs[^1] (with up to 1152 GPUs per POD) and a Core POD. The following table describes the different types of compute found in the data center.

| Function | POD | Comment |
| :---- | :---- | :---- |
| GPU Compute | GPU PODs | GPUs are organized in dedicated PODs, each POD containing up to 1152 GPUs |
| Control Nodes | CORE POD | Control nodes are the compute for various control planes and operator services  |
| Gen Purpose Nodes | CORE POD | non-GPU compute available for user workload or other services |
| High speed Storage | CORE POD | Server-specific SDS nodes or appliances |
| Utility Cluster | CORE POD | Foundational element to bootstrap the data center |
| DC Edge Cluster | CORE POD | Networking interface to the outside world including firewalls |

The POD construct should not be confused with a Kubernetes Pod. The POD is describing a standardized physical building block of the Datacenter. A kubernetes pod is a deployable kubernetes unit.

# NCP Software Reference Guide Introduction

The NCP Software Reference Guide takes a layered approach. Described here is the abstracted end-state layered architecture.

## Tenant Compute View

Looking at the picture below, it can be seen that the stack sits on top of the NCP hardware RA infrastructure. A later revision will address some of the “day 0” and “day 1” considerations, while this section focuses on “day 2” or normal operation.

Additionally, while the following diagram provides an abstracted view of how the tenant-consumed compute resources are constructed, all of the underlying services that deliver these capabilities are constructed as the NCP sees fit (e.g. the Cloud Control Plane, the infrastructure managing Kubernetes (k8s), the switch management, etc).

> *Image removed from this copy: Tenant compute view.*

Elaborating on this picture, it consists of three layers above the HW RA:

* **Infrastructure-as-a-Service (IaaS)** - This layer is responsible for both Bare Metal (BM) and Virtual Machines (VM) as consumable infrastructure - An NCP may choose to offer just bare metal, just virtual machines or both depending on their needs. While in the ideal world this implies a robust service that responds to User Interface (UI) or Application Programming Interface (API) calls and creates isolated and fully sanitized resources, this can also be any process that can define and create infrastructure for a tenant.
* **Container-as-a-Service (CaaS)** - Sitting above the IaaS layer is the CaaS layer with Managed Kubernetes. The managed K8s solution provides the end user with all the advantages of K8s (extensibility, modularity, API driven, auto-scaling, simplified scheduling, etc) while providing the operational abstraction and automation of a managed service. This can be independently provided by the NCP or can be delivered as part of an integrated AI platform. Note: NVIDIA believes that Kubernetes, while not the only path to “cloud-native”, is the recommended solution for cloud-native AI.
* **AI Platform-as-a-Service (PaaS) -** sitting at the top of the layer diagram, is the primary application to enable GPU-based AI workloads. Slurm is widely used for training and HPC use cases today, but there is an increasing migration to other Cloud Native AI platforms that are good for model development, inference and training (e.g. Lepton, Run.AI, and any number of industry platforms).
* **Slurm -**  Slurm, while not a cloud-native AI PaaS, is a well-known single-tenant AI platform especially useful for HPC and training jobs.  It handles job queuing, prioritization, and execution, making it the backbone of many supercomputers and research clusters. When running Slurm, the NCP can use the open-source version or NVIDIA’s BCM Slurm which is tailored to work well with NVIDIA GPUs.
* **Other Workloads/Native Applications -** there are general purpose compute servers available in the core/ancillary POD in the Data Center. These workloads (business logic, load balancers, database service, etc) must be serviced as first-class citizens by the NCP software stack and may garner different choices.  For example, an NCP may choose to not support multiple VMs on a single GPU node, but may want to on a general purpose compute node.  This is shown here for completeness.

## Operator View

The NCP Software Reference Guide is not opinionated on all of the services and capabilities in the data center. That is left to the NCP to decide. Thus, what is shown below is a generalized view of the type of things expected to be found running in the Core POD pictured in the first section.

> *Image removed from this copy: Operator view.*

A few of these services are key technologies for the NCP Software Reference Guide, such as the Software Defined Networking (SDN) controller and the AI Platform control planes, and will be discussed later in this document. The rest are just listed here for consideration.

# NCP Software Reference Guide

NVIDIA NCP Software Reference Guide is targeted at a cloud infrastructure-native software stack for GB200, GB300 and beyond. This means that that stack is more similar to what is seen at AWS, GCP, or Azure, though optimized and simplified for an AI factory.

## Infrastructure-as-a-Service Architecture

### Introduction

The IaaS layer provides scalable bare metal and virtual machines (both called instances) to users, allowing tenants to run their applications without having to manage the underlying physical infrastructure. The IaaS layer should provide a range of offerings that can be customized by the NCP, configuring dimensions like general purpose compute size, memory, storage, and GPU capacity.

The IaaS system is focused on providing compute instances, be it bare metal or virtual machines, to service a variety of tenant requirements.  NVIDIA does see some clear advantages to shifting towards VMs.  The reason is fourfold. First, virtualization enables multiple tenants (or same tenant workloads) to leverage the same physical machine resources in a more fungible, secure, and scalable way. For example, many tenants may only want 1-2 GPUs, but all of the infrastructure has 4 GPUs to a physical machine. The virtual machine layer would allow two VMs to be scheduled to the same physical machine, with each tenant receiving 1-2 GPUs and the associated other resources. Second, virtualization creates enhanced workload isolation within the tenancy, between tenants, and between the tenant and the operator (versus something like containers on an operator stack). Third, it simplifies the lifecycle management tasks the tenant has to go through as compared to operating a bare metal machine or their own physical infrastructure. Fourth, it greatly reduces the time it takes for provisioning new tenants and new machines.

### IaaS Architecture

The following diagram defines the major components of the IaaS system that are considered part of the Data Center Management (DCM) functionality. This includes the Cloud Control Plane (CCP), Software Defined Networking (SDN), Compute Service, and Software Defined Storage (SDS).

**IaaS DCM Components**

> *Image removed from this copy: IaaS DCM components.*

These components work together to build a CSP-like infrastructure-as-a-service system.

### Cloud Control Plane (CCP)

The Cloud Control Plane, which is sometimes called a Cloud Management System (CMS) or Cloud Management Platform (CMP), is the public facing control plane for the IaaS environment. It provides users and administrators an interface to provision and manage compute, networking, and storage. This system interacts with the other components of the IaaS system to orchestrate the inbound requests.

Fundamentally, the CCP abstracts the underlying IaaS system and:

* Provides the control plane API / UI to admins and users
* Authenticates and authorizes access via IAM (Identity and Access Management)
* Orchestrates user intent to backend service calls (including multi-data hall placement)
* Enforces per-tenant quotas
* Informs a metering and billing system
* Checks resource availability

### Compute Service

The Compute Service is responsible for managing bare metal (BM)  and virtual machine (VM)  instances and their full lifecycle.  This applies to all the compute in the data center, including GPU nodes, general purpose nodes, and potentially software-defined storage nodes. The Compute Service deals with:

* Instance Lifecycle (create, start/stop, terminate, reboot, placement)
* Instance Management (ex. Get VM Status, Attach Volume)
* Monitor Instance (get logs, get metrics)
* Instance Networking (Assign IP to Instance, attach virtual NIC to instance)
* Sanitize compute resources between tenants
* Tenant Isolation, as described in more depth in the *Isolation and Security* chapter later in this document

The Compute Service must deal with things like instance placement to optimize network traffic and proximity to other tenant resources, bin-packing VMs into the physical machines, managing Compute Service-managed (active) machine inventory and status, keeping firmware up-to-date, keeping hypervisors / OSes patched, and many other things.  Note this inventory does not replace other inventory systems like the one maintained by the Data Center Infrastructure Manager (DCIM).

The service may also be responsible for the original machine ingestion to build the machine inventory and making sure that all machines are initially reachable, though this can be delegated and achieved in multiple ways.

The following describes logical components that make up the Compute Service. A specific implementation may partition in various different ways, but the capabilities should be present.

**Machine Lifecycle Manager** - This is responsible for the overall operation. This includes the initial discovery and ingestion of the physical machines into the database, running the placement algorithm to decide which to provision (VM-enabled or BM), provisioning the physical machines, and wiping the machines between tenants. It also does firmware updates, BMC management, IP allocation, OS installs, and several other requirements.

**Instance Database** - maintains information on all physical machines and instances that it manages. There may be multiple physical databases comprising this logical function.

**VM Control Plane** - This is responsible for receiving BM machines from the Machine Lifecycle Manager and responding to any virtualized instance requests from the CCP. The NVIDIA recommendation is to follow a more cloud-native approach based on Kubevirt and k8s. This must do the VM bin packing and event monitoring.

**PXE Boot Server** - The PXE (Pre-boot eXecution Environment) boot server responds to a request from a booting node, and loads a minimal OS and a provisioning agent. The provision agent can be used to test the node, update all the firmware on the platform, and install a Bare Metal image (tenant OS and cloud-init configuration) or Virtual Machine image (base OS/hypervisor + core components). *May logically be part of the Lifecycle Manager.*

### Software Defined Network (SDN) Layer

With Software Defined Networking, the network control plane is separated from the data plane to enable a centralized and programmable management for the network behavior. Thus, rather than having a system administrator manually go to switches and routers to update behavior, it can all be updated programmatically by the SDN controller. This is crucial for a data center being operated to provide dynamic compute-on-demand services, with the SDN layer enabling automation, scalability, and multi-tenant isolation.

The centralized components consist of two primary components:

* **Network Manager**
  * Provides the control plane API to define the logical network
  * Converts the API calls to high level intent and delegates the physical implementation to the SDN Controller
  * Handles the book keeping aspects of the API calls (e.g. assigning VPC ID & CIDR, creates database entries, allocates VNIs, etc)
  * Does IP Address Management (IPAM) and provides DHCP Service
* **SDN Controller**
  * Converts the intent from the network manager into functional configuration on the distributed SDN components
  * Does any initial computation required (e.g. build the VxLAN overlays)
  * Programs the physical hardware (program vSwitch encapsulation rules into NICs, program VRF configurations into NVSwitches and InfiniBand Switches)

> *Image removed from this copy: SDN system built on NVIDIA technologies.*

The above picture shows the SDN system built on top of NVIDIA technologies.  While this is not the only way to construct the SDN, it is shown this way to explain the relevant technologies.

* DOCA/HBN - DOCA is a framework and runtime for the Bluefield DPU.  It includes many capabilities that could be relevant, including the Host-Based Networking capability that provides the full L3 routing and networking layer offloading L2/L3 overlays and EVPN.
* Switch OS’s: MLNX-OS for the IB Switches and Cumulus for the Spectrum Switches to manage network operations in a Linux-based OS.
* NMX-{M,C,T} - consists of three components to manage an NVSwitch-based interconnect and is discussed more in the NVLink section below.  NMX-Controller and NMX-Telemetry run on the switch node while NMX-M can aggregate the management of a cluster of NVLink switches.
* UFM - similar to NMX-M for NVLink, UFM is the control and management plane for an IB fabric.
* NETq - thai is a network operations, visibility and analytics platform that works with Cumulus OS and SONiC OS. This is sometimes not used as the final telemetry collection when correlating across networking and workloads.

#### Creating VPCs

As described, the primary role of the SDN controller is to build the intended VPCs based on the network manager requests. This specification assumes compliances to the NVIDIA Hardware RA, and thus the presence of NVIDIA switches, Connect-X NICs, and Bluefield DPUs.

To correctly create a VPC for one or more tenants, it is imperative to partition all three networks a tenant can access.

**Partitioning the Tenant Access Network (TAN, aka north-south) -** The TAN is Ethernet-based. The preferred model for partitioning this is to load the Bluefield DPU with the Host Based Networking (HBN) or similar SDN agent as pictured above. The SDN Controller is responsible for configuring the network overlay offload functionality (e.g. VxLAN or GENEVE) for the tenant VPC in the DPU via SMN issued commands.

A second alternate option is to rely on fabric-based network virtualization by using the Virtual Routing Function (VRF) capabilities of Spectrum. This allows the creation of a per-tenant logical router and the switch will forward directly to other tenant IPs on the leaf switch  or apply an L3 VxLAN encapsulation to route over the wider datacenter fabric before decapsulation at the final leaf switch.

The first approach is preferred as edge-based network virtualization is considered better and has a smaller blast radius if there are some misconfiguration issues.

**Partitioning the Cluster Interconnect Network (CIN, aka east-west) -** The CIN partitioning differs when using Infiniband versus Ethernet. Both are valid, though Ethernet scales better and has more multi-tenant capabilities.

For Infiniband, the IB switches support the concept of a Partition Key, or PKEY. This is a 16-bit key that effectively identifies which VPC to send the IB packet on. The IB NIC typically associates the PKEY of the tenant based on the queue-pair that the transmission is sent on. The specific queue-pair to VPC/PKEY mapping is configured by the subnet manager of UFM.

For an Ethernet-based CIN solution, the SDN needs to make the same choice described for the TAN - namely whether to do edge-based fabric isolation (edge VxLAN or GENEVE with encap/decap) or switch-based (VRF).

#### Other Network Constructs to Consideration

In most cloud data centers, there are two other logical networks, the Shared Services network and the Metadata network.

The Shared Services Network (or Shared Network for short) provides access to shared operational services like a container/image registry, IAM Gateway, and monitoring/ logging.  This is implemented on the physical TAN network, but needs to be secured so that tenants can’t talk to other tenants (who also have access to the Shared Network). Hence, it must be configured to only allow inbound traffic from all tenants to a shared service and the resulting return traffic from the service to the requesting tenant.  But all tenant-to-tenant traffic must be blocked.   There are several ways to implement this.  One way, when leveraging the DOCA/HBN capability, is to have the SDN control plane provision the DPU such as providing very minimal route leaks for only the necessary services.

Like the Shared Network, the Metadata Network is a very specific shared service to primarily support boot-time configuration of BMs, VMs, and k8s workers. So services like iPXE, cloud-init, DHCP, and kubelet registration would run here.  Because these are specific, critical control plane shared services, this is an even more security-sensitive network.  Hence, it is best to run across the SMN network.  When using the DOCA/HBN library, it is possible to run a metadata proxy on the DPU to do this.

**Partitioning the NVLink Network (aka Scale-Up Network) -**

The NVLink switch operates very much like an Infiniband switch from the perspective of a tenant network. It uses the same construct of a PKEY to map to VPCs. The SDN controller has two options on how to program the PKEYs in the NVSwitch. The first, and the recommended path, is to use the switch management-plane service NMX-M to program the PKEY mapping across all of the different NVSwitches for the VPC. The second, and more complex path, is to have the SDN Controller talk directly to each of the NMX-C controllers that run at each rack to program each NVSwitch. NMX-M provides the simplest path to manage the NVSwitch domain while NMX-C provides a building block an NCP can use to integrate with their own telemetry, SDN, and other tools.

### Storage Systems and Software Defined Storage (SDS) Layer

Bare metal servers, virtual machines and Kubernetes clusters all need access to storage. There are two classes of storage - ephemeral and persistent. Ephemeral is provided by access to (typically local) drives that are erased between tenants. Persistent provides access to a mix of block, file, and object storage across the network. The SDS is responsible for managing the provisioning, pooling, and scaling of these three types of storage. This is accessed through the Cloud Control Plane.

> *Image removed from this copy: SDS system.*

The SDS system has two primary components:

* **SDS Controller**
  * This is the tenant-facing control plane
  * Provides the northbound APIs (CreateVolume, DeleteVolume, SetPolicy, etc)
  * Provides the Policy Engine to enforce quotas, QoS, and security
  * Namespace Manager to track the logical view of storage
  * Southbound driver to translate commands to the correct storage target mechanics
* **Cluster Orchestrator**
  * This is the infrastructure facing control plane
  * Node Manager manages the physical node lifecycle
  * Placement Engine applies physical constraints to placement (e.g. replicas across power domains)
  * Detect failures and manage recovery, manage upgrades, etc.

Beyond SDS controller and cluster orchestrator, there are the actual storage targets (like VAST, WEKA, Lustre, NFS, etc) and potential data plane services (snapshots, data imports, etc).

In some cases, such as larger Inference-focused clusters, technologies like NVIDIA’s CMX enable high-bandwidth KV cache sharing across racks in an AI factory.

## Container-as-a-Service: Kubernetes

Kubernetes is the foundational orchestration layer for both AI training and inference when workloads are packaged as containers (e.g. NVIDIA NIM or custom ML containers).  Containerization is essential for many AI models because they enable distinct CUDA, framework and library versioning.  Enabling these via containers creates reproducibility and portability.

Kubernetes provides a cloud-native approach to AI. As defined by the Cloud Native Computing Foundation (CNCF), Cloud Native technologies enable organizations to operate scalable applications within modern, dynamic environments through the use of containers, service meshes, microservices, immutable infrastructure, and declarative APIs. This approach yields resilient, manageable, and observable systems, facilitating predictable adaptability with minimal operational overhead. For AI infrastructure providers, Kubernetes offers the foundational abstraction that can support the demanding scale of ML/AI inference and training workloads.

### Kubernetes Usage and Personas in ML/AI

The cloud-native approach of Kubernetes has benefits across multiple personas:

* **AI Practitioners (ML Engineers, Data Scientists)** – require reproducible training environments, distributed job orchestration, and scalable experimentation.

* **Developers (Software Engineers, Architects)** – integrate trained models into applications and require scalable inference backends.

* **Deployers (DevOps Engineers, SREs, Platform Engineers)** – operate multi-tenant GPU clusters with observability, policy, and cost controls.

Kubernetes provides a consistent control plane across these roles, abstracting infrastructure while preserving flexibility for specialized GPU workloads.

Kubernetes satisfies two main use cases for GPU service providers:

* Hosting K8s-native control planes that use Custom Resource Definitions (CRDs) for APIs: Operators extend Kubernetes functionality, leveraging CRDs to manage services. Many services, such as the SDN and SDS controllers, are typically hosted by k8s-native control planes.The overall orchestration should be a dedicated per-tenant k8s clusters or similar use-case appropriate isolation mechanism.

* Hosting observable, serviceable, and secure GPU workloads (training and inference):
  * Observability: Cloud Native tools such as OpenTelemetry and Prometheus are critical for monitoring load, access rates, response latency, and model performance to detect drift and ensure reliability. Specifically for Generative AI, OpenLLMetry, built upon OpenTelemetry, provides vendor-neutral instrumentation to enhance LLM usage over time, given their non-traditional debuggability. NVIDIA offers various tools for GPU telemetry. Infrastructure monitoring is crucial, especially for long-running AI training workloads, to detect anomalies in GPUs and networking that could lead to job crashes or performance degradation not evident through standard metrics.
  * Serviceability (Node Health detection and break/fix remediation): Kubernetes nodes operate with an Unschedulable=false state to indicate readiness. Node health can be monitored in-band by the Node Problem Detector (NPD) and out-of-band by embedded hardware systems management agents. In the event of a node failure, NVIDIA GPU health and diagnostic tools can be automated to collect information on the underlying hardware. NCPs are expected to support break/fix procedures and sparing strategies, whether for individual GPU nodes or entire rack-scale fault domains.
  * Security (DevSecOps, immutable infrastructure, and policy-as-code): Containerizing AI models as Open Container Initiative (OCI) artifacts facilitates hosting in registries, enables caching, and allows the application of software supply chain best practices such as artifact signing, validation, attestation, and aligning with immutable infrastructure and DevSecOps principles. For security at the platform layer, policy enforcement tools like Kyverno ensure containerized workloads run with least privilege.

A good GPU-optimized managed-Kubernetes offering is one that:

* Abstracts k8s CP nodes such that cloud consumers need only specify the required high-availability and/or scalability for the k8s control plane.
* Supports k8s version 1.34 or later which enables Dynamic Resource Allocation (DRA) for flexible GPU sharing and allocation, plus support for IMEX in rack-scale GPU clusters.
* Allows cloud consumers to bring their own GPU-optimized node OS or offers to provide one that integrates with other managed services.
* Supports managed-node groups and/or cluster node autoscaling such as Karpenter.sh.
* Provides industry-standard integration with high-performance storage (CSI) and networking (CNI) optimized for the cloud provider’s storage and network services.
* Supports topology discovery for k8s worker nodes in rail-aligned clusters. This enables topology-aware gang-scheduling for distributed training and disaggregated inference workloads.
* Aligned with the Cloud Native Computing Foundation, specifically:
  * Complies with CNCF certification for K8s distribution
  * Complies with CNCF emerging Cloud Native AI conformance initiative

### K8s-Native ML/AI Frameworks and Tools

NVIDIA AI Enterprise (NVAIE) stands out as a prime example of a CNAI tool for MLOps and agentic apps, leveraging Kubernetes principles like declarative APIs, composability, and portability. It implements individual microservices for each stage of the ML lifecycle, using components like the Kubeflow Training Operator for distributed training, and k8s-native Dynamo for model serving.

For efficient ML/AI, advanced scheduling support is evolving through projects like NVIDIA KAI and Grove. KEDA (Kubernetes Event Driven Autoscaling) is well-suited for event-driven hosting, optimizing resource usage and cost. Furthermore, general-purpose distributed computing engines such as Ray, along with KubeRay, provide a unified ML platform that complements the Cloud Native ecosystem by focusing on computation, collaborating extensively with Kubernetes communities to enhance production ML pipeline performance and reduce inference costs significantly. The integration of JupyterLab with Kubernetes allows AI practitioners to iterate more quickly within a familiar environment, abstracting away complex Kubernetes details.

### Kubernetes Architecture for ML/AI

The architectural strength of Kubernetes for ML/AI lies in its inherent ability to orchestrate complex, distributed workflows efficiently. GPU service providers must support the distinct needs of Generative AI, which demands extremely high computational power from specialized hardware, massive and diverse datasets for training, complex iterative training, and highly scalable and elastic infrastructure for model serving.

Dynamic Resource Allocation (DRA), now a GA API in K8s v1.34, offers greater flexibility in managing specialized hardware.

Kubernetes manages the allocation of GPUs (with RoCE NICs) that require virtualization support, drivers, and sharing capabilities. NVIDIA technologies such as Multi-Instance GPU (MIG) and Multi-Process Service (MPS) further enhance GPU utilization by partitioning a single physical GPU into independent instances thus allowing efficient sharing of resources. For optimal cost control and sustainability, optimal resource sizing and reactive scheduling are paramount, especially for expensive and highly-contested GPU accelerators.

The Kubernetes scheduler is evolving to better support GPU sharing and multi-tenancy, with APIs for remote (non node-local) resources such as Multi-Node NVLink accessed IMEX.

High-performance storage is essential for Generative AI, handling diverse data types and providing low-latency access. High bandwidth and low latency networking is crucial for data transfer and model synchronization during distributed training. Kubernetes Container Storage and Network interfaces offer standard interfaces to abstract integration.

By embracing Kubernetes, CSPs and NCPs can offer a robust, scalable, and cost-efficient platform that addresses the unique and evolving demands of the ML/AI landscape, providing a strategic advantage in a competitive market.

## AI Platform-as-a-Service

The NCP Software Reference Guide is intended to run a wide range of industry AI platforms to best enable the NCP and their customer workloads. There are many examples, like Amazon Sagemaker, Redhat Inference Server, NVIDIA NIMs and NEMO, Skypilot, SLURM (and Slinky), Run:AI  and more.

This document will not describe each of those AI platforms - this is for the ISV and NCPs to select what works best for their customers. NVIDIA does offer a variety of options here, including Run:AI, NVCF and Lepton.

# Telemetry & Observability

The end-to-end observability architecture of an AI data center described below follows a similar model to that of a traditional data center, but the amount of data and components involved grows meaningfully.  Specifically, more care needs to be taken for:

* GPUs and other accelerators
* Diversity of high speed networks
* Higher data throughput and storage
* Higher scale coordination (e.g. large scale training)

The architecture relies on the three pillars of observability:

* **Logs** – Event records generated by applications, infrastructure services, operating systems, and hardware
* **Metrics** – Quantitative measurements such as utilization, throughput, latency, capacity, and health
* **Traces** – End-to-end request and workflow visibility across distributed systems

 This information is harvested across the AI data center and is normalized and correlated through an OpenTelemetry (OTel) pipeline before they follow a hot path (operational) observability backend and a cold path (analytical) observability backend.  Correlation is critical (via timestamps, resource IDs, Trace IDs) in order to relate the different signals to each other and to accurately relate it to a tenant or a service.

## Reference Architecture

The primary motivation for the general form of the architecture is to provide a vendor-neutral architecture that partners and users can instrument and to do so in a way that balances operational speed with long-term storage costs.

> *Image removed from this copy: Observability reference architecture.*

An AI datacenter should have a unified observability solution that provides visibility into the data center operations, providing the necessary tooling to ultimately get to high performance at scale and achieving the right target SLAs for customers.

## Data Generation and Node Collection Layer

Data originates from three primary sources.

* **Applications**: Applications send *metrics* (measurements of your applications like latency, throughput, GPU utilization) and *traces* (end-to-end path of a request or operation) using the OpenTelemetry SDK.
* **Hosts/VMs/Pods/Containers/GPUs:** These produce system logs and hardware metrics.  Applications write to stdout and the underlying runtimes collect (e.g. systemd-journald or K8s Container Runtime Interface or CRI).  Other system metrics - such as GPU telemetry - are gathered by node agents like DCGM Exporter.
*  **Network Infrastructure:** All of the different networking equipment expose telemetry via gNMI or OpenConfig.  These signals capture fabric health, congestion, utilization and others key to operating training or inference workloads.

There is typically an Otel (Collector) Agent that runs locally on every node, collecting all of the data described above.  This agent can do some lightweight processing like batching, performing local data enrichment, and compression before doing an OTLP push to the gateway.

## Ingestion and Processing Layer

The OTEL Agent running at the node forwards the normalized telemetry to the OTEL Collector Gateway.  The gateway provides centralized and scalable processing.  Its primary responsibility includes:

* Applying processors (e.g., filtering, sampling, transformations)
* Fan-out routing to multiple backends
* Enforcing security and tenancy boundaries
* Providing a consistent OTLP-based ingestion surface for all workloads

The agent–gateway model improves resiliency, reduces network exposure, and decentralizes processing.

Just below the OTEL Gateway, the stream processor (e.g. Kafka) acts as a resilience buffer between the Gateway and storage backends.  This is critical in a large GPU cluster, where thousands of GPUs may simultaneously want to send data that could otherwise overwhelm the backend during a traffic spike.  This buffer decouples the ingestion from the storage.

## Storage and Analysis Backend(s)

The storage and analysis backends are split into a hot path and a cold path.  While other variants exist (like hierarchical persistence) this hot/cold split is described as the common and most straightforward mechanism.

### Hot Path: Operational Observability

The hot path supports real-time monitoring, incident response, and operational dashboards. The goal is instant access to recent data for debugging live incidents.  This is achieved by splitting the different data types into different index stores:

* Log Aggregation Store (e.g., Loki)
* Distributed Trace Backend (e.g., Tempo)
* Metrics TSDB (e.g., Prometheus)

From these data stores, a variety of visualizations and dashboards correlated to the captured metrics, traces and logs, can be generated in real-time.  Hot-path data is typically retained for 1–2 weeks, optimized for high-performance queries, alerting, and fast troubleshooting.

### Cold Path: Long-Term Analytics

In parallel, the gateway also exports correlated telemetry into the cold path for long-term storage and analysis. An optional stream processor (e.g., Kafka, Spark) is used to reshape, downsample, or enrich telemetry before writing it to the Telemetry Data Lake (low-cost object storage).

The data lake stores all three signal types—logs, traces, and metrics—in open formats such as Parquet. Query engines (e.g., Apache Spark, Trino, DuckDB) support large-scale analytics, capacity planning, cost attribution, SLO modeling, and historical investigations. Cold-path data is retained for months to years.

## Key Benefits

This architecture provides the following benefits:

1. Cost Efficient - Splitting the hot and cold path in an environment that produces so much telemetry data can save a large fraction of the data by moving the long-term storage to a cheap object store (rather than fast SSDs).
2. Vendor Agnostic - OpenTelmetry at the core enables backends to be changed without impacting application code
3. Resilience - Some key design patterns like the local OTel Agent and the Resilience Buffer eliminate data loss.

It achieves these by enabling the instrumentation of applications and infrastructure using standard OTel libraries and produces telemetry that integrates with both operational and analytical observability layers.

## Observability Principles

In the above architectural view, it is important to recognize that all data is not always available for a particular persona - similar to Break-Fix.  Specifically, consider that the information is normally split across the Infrastructure Operator Domain (IOD) and Tenant Domain (TD).  Hence, when designing the observability strategy for an infrastructure operator, it is critical to:

* Focus on the telemetry available in the IOD
* Recognize that most tenants will not share data with the Infrastructure Operator
* Design for root cause analysis (RCA), not dashboards.
* Recognize that correlation is more important than collection.
* Identify which information to share from the IOD to the TD to help tenants debug

**Universal Baseline**

Hardware and infrastructure telemetry form the universal observability baseline across all NCP deployment models.

## Service Model Reality

The observability capabilities of an NCP are determined primarily by:

* The service model they operate
* The infrastructure layers they control
* The telemetry access tenants permit

Not all NCP deployment models provide access to the same telemetry sources. Observability requirements and implementation choices should be aligned with the service model being offered.

| Visibility | HWaaS, BMaaS | VMaaS | K8s-aaS | PaaS |
| :---- | :---: | :---: | :---: | :---: |
| Hardware health and inventory | X | X | X | X |
| Power and thermal telemetry | X | X | X | X |
| Network Telemetry | X | X | X | X |
| Service control plane telemetry | X | X | X | X |
| Storage backend telemetry | X | X | X | X |
| System Event Logs (SEL) | X | X | X | X |
| BMC/Redfish/IPMI Telemetry | X | X | X | X |
| CPER events/logs | X | X | X | X |
| Leak Monitoring | X | X | X | X |
| RAS catalog analysis | X | X | X | X |
| Hypervisor/host telemetry |  | X | X<sup>y</sup> | X<sup>y</sup> |
| VM lifecycle state |  | X | X<sup>y</sup> | X<sup>y</sup> |
| Selected GPU telemetry (ONLY if vGPU - not typical) |  | X<sup>z</sup> | X | X |
| K8s Node Metrics |  |  | X | X |
| Container Logs |  |  | partial | X |
| K8s events |  |  | X | X |
| K8s/Platform telemetry |  |  | X | X |
| Infrastructure traces |  |  | X | X |
| GPU telemetry |  |  | X | X |
| Cluster health and performance metrics |  |  | X | X |
| Workload scheduler metrics |  |  | subset | X |
| KV cache metrics |  |  |  | X |
| Job telemetry  |  |  |  | X |
| Model metrics |  |  |  | X |

<sup>y</sup> if k8s/PaaS running on a VM
<sup>z</sup> only available when running a vGPU model (otherwise GPU driver is passed through to the VM)

## Telemetry & Logs Common Use Cases

With the available telemetry as described above, the infrastructure operator now has the sufficient information to debug.

| NCP Operator Visibility Signals | Telemetry Use Cases | Logs Use Cases |
| :---- | :---- | :---- |
| HWaaS/BMaaS Visibility Signals | - Hardware failure diagnosis<br>- Dispatch decisions<br>- Lifecycle management<br>- Environmental monitoring<br>- Monetization / Customer Experience<br>- Fabric failure diagnosis<br>- Performance troubleshooting<br>- Connectivity investigations<br>- GPU comms bottleneck analysis<br>- Storage failure diagnosis<br>- Capacity planning<br>- Performance troubleshooting | - Hardware fault detection<br>- Environmental monitoring<br>- Firmware diagnostics<br>- Break-fix operations |
| VMaaS | - Node failure diagnosis<br>- Capacity management<br>- Resource utilization monitoring | - Kernel logs<br>- System service logs<br>- Audit logs<br>- Boot logs |
| K8s/PaaS | - GPU failure diagnosis<br>- Performance troubleshooting<br>- AI workload monitoring | - Platform troubleshooting<br>- Workload investigations<br>- Cluster health analysis |

### Telemetry Correlation and Labeling

Telemetry should include sufficient metadata to enable correlation across infrastructure layers and accelerate incident investigations.

Recommended labels include:

* Cluster
* Node
* Device (GPU, NIC, Storage)
* Service
* Timestamp

Where appropriate and contractually permitted:

* Tenant identifier
* Project identifier
* Namespace

The objective is to correlate telemetry across:

**Node → GPU → Network → Storage → Service → Incident**

## Incident Investigation Readiness

Observability should enable operators to rapidly answer the following questions during an incident.

### Which node failed?

Required telemetry:

* Node identity
* Node health status
* Host telemetry

### Which GPU was impacted?

Required telemetry:

* GPU telemetry
* XID events
* GPU health indicators

### What error occurred?

Required telemetry:

* System logs
* SEL events
* Kernel events
* Driver logs

### When did the issue start?

Required telemetry:

* Timestamped logs
* Timestamped metrics
* Event history

### What else was affected?

Required telemetry:

* Correlated infrastructure telemetry
* Network telemetry
* Storage telemetry
* Platform telemetry

### Common Observability Gaps

Common issues that complicate incident investigations include:

* Missing GPU error logs
* Logs lost after reboot or node replacement
* Missing node-to-device correlation
* Metrics collected without sufficient labeling
* Unsynchronized timestamps across telemetry sources

### What Good Looks Like

An NCP is operationally ready when:

* Hardware failures can be diagnosed from collected telemetry
* Logs persist beyond node lifecycle events
* GPU, node, network, and storage issues can be correlated
* No critical telemetry gaps exist during incidents
* NVIDIA support requests can be fulfilled without additional data collection

# Break-Fix Architecture

The mission of the NCP Software Reference Guide break-fix system is to ensure that tenants have (pick a target: 99% uptime) availability on clusters through automations that:

1. Ensure healthy cluster hand-off from cloud provider to tenant
2. Passively screen, triage, and remediate hardware (field diags-\>RMA) and software components (Applying updates such as firmware, software upgrades, and system reboots)
3. Minimize human intervention required to fix broken nodes

The focus is to create a day 2 Break-Fix system that is focused on monitoring and, to the greatest extent possible, automating the remediation of the GPU-based compute nodes. Day 2 is defined as once the data center is online and validated and ready for normal tenant operation. It is critical to minimize downtime.

## Break-Fix Overview

The intent of the Break-Fix architecture is to “detect, triage, remediate, and validate” GPU nodes for AI infrastructure. This is sometimes referred to as health checks and break-fix, but this document will consider break-fix to be inclusive of the health checks. The goal of this section is to describe how one can create a robust Break-Fix architecture that can be operationalized across a wide array of AI platforms and workloads and operated by an NCP.

While the architecture can be expanded to support traditional compute nodes, the focus of this document is on GPU nodes. By creating an automated way to handle break-fix scenarios, especially ones where the entire fix can be deployed without human intervention, the resulting up time can be made significantly better.

## Break Fix

The Break-fix architecture should be thought of as having two primary domains. The first domain, the Tenant Domain (TD), includes all break-fix operations done while the node or GPU is in possession of a tenant. The second domain, the Infrastructure Operator Domain (IOD), includes all break-fix operations done while the machine is in control of the infrastructure operator. The notable exception to this split is that continuous/offline checks are performed by the IOD even when a machine is part of the Tenant Domain.  It is important to keep these two domains logically separated.

The TD domain has three primary roles:

1. Continuous in-band Node Health Checks: This requires the tenant to run a set of health checks on a regular heart beat to inform the break-fix system on the overall health of each note. Thus, the Tenant must opt-in to running continuous health checks and participating in the overall break-fix flow
2. Tenant Remediation: Where possible, the goal of the break-fix system is to fix any unhealthy nodes as quickly as possible while minimizing impact to the tenant. Many issues can be handled without removing the node from circulation, such as doing a PCIe GPU reset.
3. Node Return: If the node health checks identify an issue that cannot be remediated while in the tenant's possession, the tenant must agree to return the node to the IOD domain for further action. This could result in another node getting allocated or it could result in a reduced set of capabilities for the tenant.

The IOD (Infrastructure Operator Domain) domain has three primary roles.

1. Initial Node Validation: A key principle is to make sure that the IaaS service always delivers a known-good-node to the tenant upon initial vending. Thus, while a node is under the IOD, the infrastructure operator needs to be doing node health checks and making sure the node is functioning as expected (to the extent the tests can show).
2. Continuous Offline Node Health Checks: Some health checks can be done in an offline manner, so do not require the tenant to opt in. Some examples of offline checks to the platform or data lake could be BMC query for node thermals, DPU heartbeat, and log file monitoring to find indications of issues. As mentioned, this is being done by the IOD even when the machine is in the Tenant Domain.
3. Node Remediation: When a node issue is identified by any mechanism, process the node (in as automated a way as possible) to remove the node from circulation, get it health, and put back into circulation

### Node Level Health Checks

There are many utilities to help with node level health checks, both created by NVIDIA and in the ecosystem. For the NCP Software Reference Guide architecture, no specific tool integration is assumed, but it is assumed that NVIDIA’s Data Center GPU Manager (DCGM) entity is used.

Pictured below, it can be observed that health checks may run at all levels of infrastructure. This is due to the fact that certain information is only available at a particular level of the stack. For example, many of the components need direct access to the GPU driver. This might exist at the Host OS level, or it might be provided as a passthru device to the VM level. The net effect is that a certain set of health checks need to run at the appropriate place.

The health check entity typically includes a harness - to run the local health checks on a regular heartbeat and to interact with the overall break-fix solution - and the actual set of checks themselves. Some health checks may run at every interval, and others may run less often or only upon request.

As health issues are detected, the health check entities will report back to the break-fix control plane to take action.

> *Image removed from this copy: Node level health checks.*

## NCP Software Reference Architecture Recap

The NCP Software Reference Guide outlines a big-picture software reference architecture for NVIDIA Cloud Partners (NCPs) to build a multi-tenant AI infrastructure for large-scale AI training and inference. The underpinning hardware is assumed to be based on the NVIDIA's Hardware Reference Architecture.

The layered software describes Infrastructure-as-a-Service (IaaS) for bare metal and virtual machines, Container-as-a-Service (CaaS) with managed Kubernetes, and Platform-as-a-Service (PaaS) for AI workloads. The overarching goal is to define a software architecture that allows AI infrastructure to be deployed on-demand, securely and quickly in the cloud.

# Performance Requirements

To meet the performance demands of multi-node AI workloads, it is important that the workload have native access to networking, GPUs and storage. This is regardless of whether operating as Bare Metal, K8s on Linux, or within a VM. Therefore, it is important to implement the hardware passthrough techniques discussed here to get optimal performance.

## Virtual Machine Networking

Networking is one of the critical performance vectors in AI. When running containers or VMs, it is imperative that the operator connect a fully provisioned SRIOV virtual NIC into either the container or the VM. Depending on your SDN system, there are a few well-known ways to do this. The following is an example of one standard way used to assign an SRIOV NIC to a VM:

1. VMaaS makes an intent-based request to the SDN to add VM X to VPC Y.
2. SDN does the mapping (assigns VPCs, configures resources, etc)
3. SDN triggers PCIe hotplug event, causing the newly defined SRIOV VF to be exposed to the host Linux Kernel
4. SDN controller binds the VF to the VFIO/QEMU

Then, when the VM gets spun up, it has the passthrough networking device present and the VM can directly communicate with the NIC hardware without any software in the host in the middle. This is done for any high performance networking path requirements. For other pod services, which are less performance critical, it may be acceptable to use a more standard CNI connected path ( or to use other SRIOV NIC resources, depending on what the operator wants to do).

Additionally, there are two performance functions that should be considered. First, it is important to think through how to configure the networking services to avoid extra encapsulation of the payload. It should be possible to enable a single tunnel for the tenant overlay network. Second, the VMaaS orchestrator should be topology-aware, so that it can land jobs in such a way to optimize connectivity for things like collectives.

## Virtualizing a GPU

Similar to the networking function, it is critical to give the VM or container direct access to the GPU hardware in order to get optimized AI performance. There are four different ways to expose a GPU.

| Use Case | Method | Comments |
| :---- | :---- | :---- |
| Exclusive GPU for a VM | VFIO/QEMU | Standard SRIOV mechanism |
| Exclusive GPU to container | NVIDIA container toolkit | Bind mounts the nodes and injects libraries |
| Multi-instance GPU (MIG) for VM/container | MIG manager + VFIO/QEMU  | Hardware partitioned GPU. Still less secure than exclusive. |
| Time-sliced "fractional' GPU | NVIDIA vGPU Manager, passthrough of the vGPU slide | Least secure model |

This is normally defined by the VMaaS or the BMaaS. For most cases, the primary method will be to allocate a full GPU to a VM, and that VM will decide how to expose it to any containers within.

## Virtual Storage

Storage is equally critical to AI workload performance. A machine, VM, or container may need access to high performance storage.  There are several practical options available:

* Ephemeral Storage: a local ephemeral can provide good performance.  Depending on the infrastructure, this may only be available for bare metal. There are many uses, but the performance driver is when the local AI applications (inference or training) cache local data and model images. To support this, the NVMe drive (or possibly a partition) should be exposed as a local volume such as /dev/nvme01.
* High Performance Parallel Storage: Vendors such as VAST and WEKA provide high performance File System and Object, while others like DDN focus specifically on file system.  Different choices make sense for different use cases.  When exposing the high performance storage as a file system, the storage path must be exposed to the user. In the VM case, VMaaS layer may simply provide the SRIOV storage NIC to the VM, and the VM is responsible for installing the storage client (e.g. NFS client for Vast / WEKA / DDN) and mounting the drive.
* A GPU cluster local storage should be considered as a solution for high performance/low latency inference workloads

A low performance file system or boot drive path can be exposed using standard K8s CSI mechanisms.

# Isolation and Security

## Workload Isolation

In a multi-tenant deployment, it is critical that the end-to-end solution provides workload isolation and resiliency. In all scenarios, it is assumed that each tenant has a fully provisioned Virtual Private Cloud to create a tenant overlay network utilized only by that tenant.

From a tenant’s viewpoint, Bare Metal provides the best node-level isolation by removing any noisy neighbors and significantly reducing the access the infrastructure operator may have, but has the highest cost (for infrastructure, for provisioning, for sanitization during node recycling, etc). As such, Virtual Machines likely fits the majority of computing needs at a lower cost.

Virtual Machines are well known constructs that can leverage many years of software and hardware evolution to create isolation between tenants. The hypervisor that hosts the VMs should isolate these VMs and protect against active and passive attacks, including resource contention attacks, memory leaks, CPU cache line leaks, and more. NVIDIA recommends configuring protective measures in the hypervisor to safeguard against hostile or noisy neighbors interfering with physical resources such as GPU, CPU, memory, and network, as well as logical resources such as storage and IP space.

Multi-tenancy on a single node, where VMs from different tenants physically execute on the same node, is inherently less secure than when a single tenant is present. Where possible, it is recommended to keep nodes aligned to a single tenant as this provides the best security and enables the attached GPUs to work together as efficiently as possible. If allocating multiple tenants to the same node, it is imperative to have a robust isolating mechanism (e.g. hardened hypervisor, utilize DPU).

For use cases like managed Kubernetes and AI Platforms, resources on the control plane side should be assigned on a per tenant basis as well to make sure that a noisy or misbehaving tenant can’t impede the operation of another tenant. Specifically, for a service like the k8s control plane, it is recommended that there is a unique control plane running per tenant.  It may be acceptable to aggregate these control planes in VMs running on the same machines as long as the isolation solution is sufficient.

Finally, when infrastructure is turned over between tenants, it is critical that the Operator remove all tenant data, or “sanitize”, from the infrastructure. This includes wiping memory, making sure all firmware across all devices is in a known good state, and “erasing” the local ephemeral drive data.

## Boot and Attestation

It is important to be confident in the integrity of the firmware and software running on a compute node. This is foundational to having secure infrastructure. The cloud operator should take a zero-trust approach on the infrastructure, and implement a secure and measured boot solution that can attest to its state.

This process should apply to every processor running an OS in the data center. This includes BMCs, DPUs, and Host Processors (x86 or ARM).

A secure multi-tenant AI Infrastructure should implement secure boot, cleanup, and attestation methods.

### Secure Boot

Secure Boot is the process that guarantees that privileged software that is loaded has been signed by a trusted vendor or operator. This is done by creating a chain of trust from one verified software entity to the next.

> *Image removed from this copy: Secure boot chain of trust.*

This chain can continue to grow up the stack as much as the operator wishes. At the end of this process, only trusted code signed by allowed agents has been loaded.

### Measured Boot

Measured Boot is designed to provide a path to detect the case where the secure boot policies or signing keys get compromised. Thus, it is not preventing bad things from happening but rather provides an audit trail of what has been loaded and run. This is created by not only validating the signatures at each stage shown above, but also by generating a hash - called a digest - of the entire binary image being loaded and storing (extending) that digest into a platform component called a TPM, or Trusted Platform Module. This trail now allows the control plane to be able to verify that the processor did load the expected sequence of software.

### Remote Attestation

The process of validating that the correct software was loaded is called remote attestation. A part of the cloud control plane, the attestation service, should ask each host TPM for the current measurements. This includes a challenge value called a nonce to be sure the response is not spoofed.  Without going into the detailed cryptographic handshakes, the TPM responds to the attestation service, who acts as the verifier to confirm the TPM responded correctly and that all measurements were done using the appropriate keys & certificates and matches golden values.

## Shared Responsibility Model

Security and compliance are shared responsibilities among the operator, tenant, and end user.

The operator oversees and controls components from the host operating system and virtualization layer through the orchestration systems, down to the physical security of the facilities where the service operates. It may also include the Platform services as well, such as when the operator is providing Lepton AI Services. They are ultimately responsible for maintaining strict tenant isolation and preventing cross-tenant data leakage.

The tenant admin, referenced below as simply the tenant, is responsible for making sure that all of the machines and services the tenant is consuming are accessed by the tenant users that are privileged to each type of service. It is their responsibility to make sure that all software platforms, like a private AI framework, are secure and configured correctly.

The tenant user, referenced below as simply the user, is responsible for the final software they install, user authentication, and securing the data that is generated or used in the application.

> *Image removed from this copy: Shared responsibility model.*

# Acronyms & Abbreviations

| Acronym | Definition |
| :---- | :---- |
| VPC | Virtual Private Cloud |
| DHCP | Dynamic Host Configuration Protocol |
| CIDR | Classless Inter-Domain Routing |
| VNI | Virtual Network Interfaces |
| VxLAN | Virtual eXtensible LAN |
| LAN | Local Area Network |
| VRF | Virtual Routing Function |
| IB | Infiniband |
| HBN | Host-Based Networking |
| NMX<br>NMX-C<br>NMX-M<br>NMX-T | NVIDIA Management and Analytics platform<br>-C = Controller<br>-M = Manager<br>-T = Telemetry |
| UFM | Unified Fabric Manager |
| NetQ | Network operations tool to provide observability into the Spectrum platform |
| DPU | Data Processing Unit (e.g. Bluefield) |
| SMN | Secure Management Network |
| QoS | Quality of Service |
| DCIM | Data Center Infrastructure Manager / Management |

| Term | Definition |
| :---- | :---- |
| Day 0 | Option 1: planning & architecture, hw delivery, initial hw validation (e.g. NVIS)<br>Option 2: provisioning, initial hardware discovery, OS install, drivers |
| Day 1 | Option 1: data center mgmt and control plane bring up (iaas, sdn, storage, k8s, etc)<br>Option 2: config and deployment, workload onboarding |
| Day 2 | Option 1: tenant onboarding and continuous operations<br>Option 2: operations, workload scaling, reclamation, application deployment |
| Node | General term that has different meaning based on context.  Specifically, it can mean a physical machine (GB200 Node) or a node in a Kubernetes cluster (which can be a VM or a BM). |

[^1]:  POD - A pod is a scalable modular unit of Infrastructure which includes servers, storage and networking. PODs can have different specialties (GPU POD, Storage POD, etc)
