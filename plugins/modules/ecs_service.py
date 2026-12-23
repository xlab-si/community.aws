#!/usr/bin/python

# Copyright: Contributors to the Ansible project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

DOCUMENTATION = r"""
---
module: ecs_service
version_added: 1.0.0
short_description: Create or terminate a service in ECS
description:
  - Creates, updates or terminates Amazon ECS services.
notes:
  - The service role specified must be assumable, that is, have a trust relationship for the ECS service,
    C(ecs.amazonaws.com). The role must have been created beforehand.
  - When deleting a service, the information returned is the state of the service prior to deletion.
  - This module requires the C(ecs:DescribeServices), C(ecs:CreateService), C(ecs:UpdateService) and
    C(ecs:DeleteService) IAM permissions.
  - Creating a service with O(tags) also requires C(ecs:TagResource). Using O(role) requires C(iam:PassRole).
  - Using names in O(network_configuration.security_groups) also requires C(ec2:DescribeSubnets) and
    C(ec2:DescribeSecurityGroups).
  - For details of the parameters and returns see U(https://boto3.readthedocs.io/en/latest/reference/services/ecs.html).
author:
  - "Mark Chance (@Java1Guy)"
  - "Darek Kaczynski (@kaczynskid)"
  - "Stephane Maarek (@simplesteph)"
  - "Zac Blazic (@zacblazic)"
options:
  state:
    description:
      - The desired state of the service.
      - V(present) creates the service, or updates it when it differs from the requested configuration.
      - V(absent) deletes the service.
      - V(deleting) waits for a service that is being deleted to be V(INACTIVE), using O(delay) and O(repeat).
        It never changes the service, and fails when the service does not exist.
    required: true
    choices: ["present", "absent", "deleting"]
    type: str
  name:
    description:
      - The name of the service.
    required: true
    type: str
    aliases: ["service"]
  cluster:
    description:
      - The name of the cluster in which the service exists.
    required: false
    type: str
    default: "default"
  task_definition:
    description:
      - The task definition the service will run.
      - Required when O(state=present), unless O(force_new_deployment=true).
      - Ignored when updating a service with a V(CODE_DEPLOY) deployment controller, in which case the task definition
        is managed by CodeDeploy and cannot be updated.
    required: false
    type: str
  load_balancers:
    description:
      - The list of load balancers defined for this service.
      - The load balancers of an existing service cannot be updated, and it is an error to do so.
      - When the deployment controller is V(CODE_DEPLOY), changes to this value are ignored and do not cause an error.
    required: false
    type: list
    elements: dict
    default: []
  desired_count:
    description:
      - The number of instantiations of the task definition to keep running on the service.
      - Required when O(state=present) and O(scheduling_strategy=REPLICA).
    required: false
    type: int
  client_token:
    description:
      - A unique, case-sensitive identifier you provide to ensure the idempotency of the request.
        Up to 32 ASCII characters are allowed.
    required: false
    type: str
    default: ""
  role:
    description:
      - The name or full ARN of the IAM role that allows the ECS container agent to make calls to your load balancer
        on your behalf.
      - Only required when using a load balancer with your service in a network mode other than V(awsvpc).
    required: false
    type: str
    default: ""
  delay:
    description:
      - The number of seconds to wait between two checks when waiting for the service to be V(INACTIVE), see O(wait)
        and O(state=deleting).
    required: false
    default: 10
    type: int
  repeat:
    description:
      - The number of checks to make when waiting for the service to be V(INACTIVE), see O(wait) and
        O(state=deleting), before failing.
    required: false
    default: 10
    type: int
  force_new_deployment:
    description:
      - Whether to force a new deployment of the service even if there are no changes.
      - When V(true), the service is always updated, so the module always reports a change.
    required: false
    type: bool
    default: false
  deployment_controller:
    description:
      - The deployment controller to use for the service.
      - When not set, the V(ECS) controller is used.
    required: false
    version_added: 4.1.0
    type: dict
    default: {}
    suboptions:
      type:
        type: str
        choices: ["ECS", "CODE_DEPLOY", "EXTERNAL"]
        description:
          - The deployment controller type to use.
  deployment_configuration:
    description:
      - Parameters that control the deployment of the service.
    required: false
    type: dict
    default: {}
    suboptions:
      maximum_percent:
        type: int
        description:
          - The upper limit, as a percentage of O(desired_count), of the tasks in a service that are allowed in the
            V(RUNNING) or V(PENDING) state during a deployment.
      minimum_healthy_percent:
        type: int
        description:
          - The lower limit, as a percentage of O(desired_count), of the tasks in a service that must remain in the
            V(RUNNING) state during a deployment.
      deployment_circuit_breaker:
        type: dict
        description:
          - The deployment circuit breaker determines whether a service deployment fails if the service cannot reach
            a steady state.
        suboptions:
          enable:
            type: bool
            description:
              - Whether a service deployment transitions to a failed state and stops launching new tasks.
          rollback:
            type: bool
            description:
              - Whether ECS rolls the service back to the last completed deployment after a failure.
  enable_execute_command:
    description:
      - Whether the execute command functionality is enabled for all the containers of the tasks of the service.
    required: false
    type: bool
    version_added: 5.4.0
  placement_constraints:
    description:
      - The placement constraints for the tasks in the service.
      - See U(https://docs.aws.amazon.com/AmazonECS/latest/APIReference/API_PlacementConstraint.html) for more details.
    required: false
    type: list
    elements: dict
    default: []
    suboptions:
      type:
        description:
          - The type of constraint, V(distinctInstance) or V(memberOf).
        type: str
      expression:
        description:
          - A cluster query language expression to apply to the constraint.
          - Must not be set when O(placement_constraints[].type=distinctInstance).
        required: false
        type: str
  purge_placement_constraints:
    version_added: 5.3.0
    description:
      - Whether existing placement constraints are replaced by O(placement_constraints).
      - When V(false), an empty O(placement_constraints) leaves the existing constraints unchanged.
        This is kept as the default for backwards compatibility.
    required: false
    type: bool
    default: false
  placement_strategy:
    description:
      - The placement strategy objects to use for tasks in your service.
      - You can specify a maximum of 5 strategy rules per service.
    required: false
    type: list
    elements: dict
    default: []
    suboptions:
      type:
        description:
          - The type of placement strategy, V(random), V(spread) or V(binpack).
        type: str
      field:
        description:
          - The field to apply the placement strategy against.
        type: str
  purge_placement_strategy:
    version_added: 5.3.0
    description:
      - Whether the existing placement strategy is replaced by O(placement_strategy).
      - When V(false), an empty O(placement_strategy) leaves the existing strategy unchanged.
        This is kept as the default for backwards compatibility.
    required: false
    type: bool
    default: false
  force_deletion:
    description:
      - Whether to forcibly delete the service.
      - Required when deleting a service with a desired count greater than zero, or without a target group.
    default: false
    type: bool
    version_added: 2.1.0
  network_configuration:
    description:
      - The network configuration of the service.
      - Only applicable for task definitions created with O(community.aws.ecs_taskdefinition#module:network_mode=awsvpc).
    type: dict
    suboptions:
      subnets:
        description:
          - A list of subnet IDs to associate with the task.
          - Required when O(network_configuration) is set.
        type: list
        elements: str
      security_groups:
        description:
          - A list of security group names or group IDs to associate with the task.
        type: list
        elements: str
      assign_public_ip:
        description:
          - Whether the elastic network interface of the task receives a public IP address.
        type: bool
  launch_type:
    description:
      - The launch type on which to run your service.
      - Mutually exclusive with O(capacity_provider_strategy).
    required: false
    choices: ["EC2", "FARGATE"]
    type: str
  capacity_provider_strategy:
    version_added: 4.0.0
    description:
      - The capacity provider strategy to use with your service.
      - You can specify a maximum of 6 providers per strategy.
      - Mutually exclusive with O(launch_type).
    required: false
    type: list
    elements: dict
    default: []
    suboptions:
      capacity_provider:
        description:
          - The name of the capacity provider.
        type: str
      weight:
        description:
          - The relative percentage of the total number of launched tasks that should use the specified provider.
        type: int
      base:
        description:
          - The minimum number of tasks that should use the specified provider.
        type: int
  platform_version:
    type: str
    description:
      - The numeric part of the platform version, or V(LATEST).
      - See U(https://docs.aws.amazon.com/AmazonECS/latest/developerguide/platform_versions.html) for more details.
    required: false
    version_added: 1.5.0
  health_check_grace_period_seconds:
    description:
      - The number of seconds to wait before health checking the tasks of a newly created or updated service.
      - Only applied when the service uses a load balancer.
    required: false
    type: int
  service_registries:
    description:
      - The service discovery registries the service registers with.
      - The registries of an existing service cannot be updated, and it is an error to do so.
    type: list
    elements: dict
    default: []
    required: false
    suboptions:
      container_name:
        description:
          - The container name for service discovery registration.
        type: str
      container_port:
        description:
          - The container port for service discovery registration.
        type: int
      arn:
        description:
          - The ARN of the service discovery registry.
        type: str
  scheduling_strategy:
    description:
      - The scheduling strategy.
      - The scheduling strategy of an existing service cannot be updated, and it is an error to do so.
      - When not set, the service is created with V(REPLICA).
    required: false
    choices: ["DAEMON", "REPLICA"]
    type: str
  wait:
    description:
      - Whether to wait for the service to be V(INACTIVE) after deleting it, using O(delay) and O(repeat).
      - Only used when O(state=absent).
    type: bool
    default: false
    version_added: 4.1.0
  propagate_tags:
    description:
      - Whether the tags are propagated from the task definition or from the service to the tasks.
      - Propagation cannot be enabled on an existing service, and it is an error to do so.
    required: false
    choices: ["TASK_DEFINITION", "SERVICE"]
    type: str
    version_added: 4.1.0
  tags:
    description:
      - A dictionary of tags to add to the service when it is created.
      - The tags of an existing service cannot be changed, and it is an error to do so.
    type: dict
    required: false
    version_added: 4.1.0
attributes:
  check_mode:
    description: Can run in check mode and report what would change without changing the target.
    support: full
  diff_mode:
    description: Will not show differences when run in diff mode.
    support: none
seealso:
  - module: community.aws.ecs_service_info
  - module: community.aws.ecs_cluster
  - module: community.aws.ecs_taskdefinition
extends_documentation_fragment:
  - amazon.aws.common.modules
  - amazon.aws.region.modules
  - amazon.aws.boto3
"""

EXAMPLES = r"""
# Note: These examples do not set authentication details, see the AWS Guide for details.

- name: Create a service
  community.aws.ecs_service:
    state: present
    name: "console-test-service"
    cluster: "new_cluster"
    task_definition: "new_cluster-task:1"
    desired_count: 0

- name: Create a service on a VPC network
  community.aws.ecs_service:
    state: present
    name: "console-test-service"
    cluster: "new_cluster"
    task_definition: "new_cluster-task:1"
    desired_count: 0
    network_configuration:
      subnets:
        - "subnet-abcd1234"
      security_groups:
        - "sg-aaaa1111"
        - "my_security_group"

- name: Delete a service
  community.aws.ecs_service:
    name: "default"
    state: absent
    cluster: "new_cluster"

- name: Delete a service and wait until it is inactive
  community.aws.ecs_service:
    name: "default"
    state: absent
    cluster: "new_cluster"
    wait: true

- name: Create a service with a custom deployment configuration, placement constraints and strategy
  community.aws.ecs_service:
    state: present
    name: "test-service"
    cluster: "test-cluster"
    task_definition: "test-task-definition"
    desired_count: 3
    deployment_configuration:
      minimum_healthy_percent: 75
      maximum_percent: 150
    placement_constraints:
      - type: "memberOf"
        expression: "attribute:flavor==test"
    placement_strategy:
      - type: "binpack"
        field: "memory"

- name: Create a service with a deployment circuit breaker
  community.aws.ecs_service:
    state: present
    name: "test-service"
    cluster: "test-cluster"
    task_definition: "test-task-definition"
    desired_count: 3
    deployment_configuration:
      deployment_circuit_breaker:
        enable: true
        rollback: true

- name: Create a service with a capacity provider strategy
  community.aws.ecs_service:
    state: present
    name: "test-service"
    cluster: "test-cluster"
    task_definition: "test-task-definition"
    desired_count: 1
    capacity_provider_strategy:
      - capacity_provider: "test-capacity-provider-1"
        weight: 1
        base: 0

- name: Create a service with tags and tag propagation
  community.aws.ecs_service:
    state: present
    name: "tags-test-service"
    cluster: "new_cluster"
    task_definition: "new_cluster-task:1"
    desired_count: 1
    tags:
      Firstname: "jane"
      lastName: "doe"
    propagate_tags: "SERVICE"
"""

RETURN = r"""
service:
  description:
    - The service.
    - When O(state=absent), the service as it was before the deletion.
    - In check mode, only the values that were requested when the service would be created.
  returned: always
  type: dict
  contains:
    serviceArn:
      description: The ARN that identifies the service.
      returned: when the service exists
      type: str
      sample: "arn:aws:ecs:us-east-1:123456789012:service/test-cluster/my-service"
    serviceName:
      description: The name of the service.
      returned: when the service exists or is created in check mode
      type: str
      sample: "my-service"
    clusterArn:
      description: The ARN of the cluster that hosts the service.
      returned: when the service exists
      type: str
      sample: "arn:aws:ecs:us-east-1:123456789012:cluster/test-cluster"
    status:
      description: The status of the service, V(ACTIVE), V(DRAINING) or V(INACTIVE).
      returned: when the service exists
      type: str
      sample: "ACTIVE"
    desiredCount:
      description: The desired number of instantiations of the task definition to keep running on the service.
      returned: when the service exists or is created in check mode
      type: int
      sample: 1
    runningCount:
      description: The number of tasks in the service that are in the V(RUNNING) state.
      returned: when the service exists
      type: int
      sample: 1
    pendingCount:
      description: The number of tasks in the service that are in the V(PENDING) state.
      returned: when the service exists
      type: int
      sample: 0
    launchType:
      description: The launch type the service uses.
      returned: when the service uses a launch type
      type: str
      sample: "FARGATE"
    capacityProviderStrategy:
      version_added: 4.0.0
      description: The capacity provider strategy the service uses.
      returned: when the service uses a capacity provider strategy
      type: list
      elements: dict
      contains:
        capacityProvider:
          description: The name of the capacity provider.
          type: str
          sample: "FARGATE"
        weight:
          description: The relative percentage of the total number of launched tasks that use the capacity provider.
          type: int
          sample: 1
        base:
          description: The minimum number of tasks that use the capacity provider.
          type: int
          sample: 0
    platformVersion:
      description: The platform version of the service.
      returned: when the service uses Fargate
      type: str
      sample: "LATEST"
    platformFamily:
      description: The operating system family of the tasks of the service.
      returned: when the service uses Fargate
      type: str
      sample: "Linux"
    taskDefinition:
      description: The ARN of the task definition used by the tasks of the service.
      returned: when the service exists or is created in check mode
      type: str
      sample: "arn:aws:ecs:us-east-1:123456789012:task-definition/my-task:1"
    deploymentConfiguration:
      description: The deployment configuration of the service.
      returned: when the service exists
      type: dict
      contains:
        maximumPercent:
          description: The upper limit on the number of tasks that are allowed in the V(RUNNING) or V(PENDING) state during a deployment.
          type: int
          sample: 200
        minimumHealthyPercent:
          description: The lower limit on the number of tasks that must remain in the V(RUNNING) state during a deployment.
          type: int
          sample: 100
        deploymentCircuitBreaker:
          description: The deployment circuit breaker of the service.
          type: dict
          contains:
            enable:
              description: Whether the circuit breaker is enabled.
              type: bool
              sample: false
            rollback:
              description: Whether the service is rolled back after a failed deployment.
              type: bool
              sample: false
        alarms:
          description: The CloudWatch alarms that determine when a deployment fails.
          type: dict
          sample: {}
    deployments:
      description: The deployments of the service.
      returned: when the service exists
      type: list
      elements: dict
      contains:
        id:
          description: The ID of the deployment.
          type: str
          sample: "ecs-svc/1234567890123456789"
        status:
          description: The status of the deployment, V(PRIMARY), V(ACTIVE) or V(INACTIVE).
          type: str
          sample: "PRIMARY"
        taskDefinition:
          description: The ARN of the task definition of the deployment.
          type: str
          sample: "arn:aws:ecs:us-east-1:123456789012:task-definition/my-task:1"
        desiredCount:
          description: The desired number of tasks of the deployment.
          type: int
          sample: 1
        pendingCount:
          description: The number of tasks of the deployment in the V(PENDING) state.
          type: int
          sample: 0
        runningCount:
          description: The number of tasks of the deployment in the V(RUNNING) state.
          type: int
          sample: 1
        failedTasks:
          description: The number of consecutively failed tasks of the deployment.
          type: int
          sample: 0
        createdAt:
          description: When the deployment was created.
          type: str
          sample: "2024-01-01 10:00:00.123000+00:00"
        updatedAt:
          description: When the deployment was last updated.
          type: str
          sample: "2024-01-01 10:01:00.123000+00:00"
        launchType:
          description: The launch type of the deployment.
          type: str
          sample: "FARGATE"
        rolloutState:
          description: The rollout state of the deployment, V(COMPLETED), V(FAILED) or V(IN_PROGRESS).
          type: str
          sample: "COMPLETED"
        rolloutStateReason:
          description: A description of the rollout state of the deployment.
          type: str
          sample: "ECS deployment ecs-svc/1234567890123456789 completed."
        networkConfiguration:
          description: The network configuration of the deployment.
          type: dict
          sample: {}
    taskSets:
      description: The task sets of the service, when it uses an external deployment controller.
      returned: when the service exists
      type: list
      elements: dict
      sample: []
    roleArn:
      description: The ARN of the IAM role associated with the service that allows ECS to register container instances with a load balancer.
      returned: when the service exists and uses a role
      type: str
      sample: "arn:aws:iam::123456789012:role/ecsServiceRole"
    events:
      description: The events of the service.
      returned: when the service exists
      type: list
      elements: dict
      contains:
        id:
          description: The ID of the event.
          type: str
          sample: "0123abcd-0123-abcd-0123-0123456789ab"
        createdAt:
          description: When the event was created.
          type: str
          sample: "2024-01-01 10:00:00.123000+00:00"
        message:
          description: The description of the event.
          type: str
          sample: "(service my-service) has reached a steady state."
    createdAt:
      description: When the service was created.
      returned: when the service exists
      type: str
      sample: "2024-01-01 10:00:00.123000+00:00"
    createdBy:
      description: The ARN of the principal that created the service.
      returned: when the service exists
      type: str
      sample: "arn:aws:iam::123456789012:role/admin"
    loadBalancers:
      description: The load balancers of the service.
      returned: when the service exists
      type: list
      elements: dict
      contains:
        targetGroupArn:
          description: The ARN of the target group associated with the service.
          type: str
          sample: "arn:aws:elasticloadbalancing:us-east-1:123456789012:targetgroup/my-tg/0123456789abcdef"
        loadBalancerName:
          description: The name of the load balancer associated with the service.
          type: str
          sample: "my-load-balancer"
        containerName:
          description: The name of the container to associate with the load balancer.
          type: str
          sample: "my-container"
        containerPort:
          description: The port on the container to associate with the load balancer.
          type: int
          sample: 80
    serviceRegistries:
      description: The service discovery registries of the service.
      returned: when the service exists
      type: list
      elements: dict
      contains:
        registryArn:
          description: The ARN of the service registry.
          type: str
          sample: "arn:aws:servicediscovery:us-east-1:123456789012:service/srv-0123456789abcdef"
        port:
          description: The port of the service registry.
          type: int
          sample: 80
        containerName:
          description: The name of the container of the service registry.
          type: str
          sample: "my-container"
        containerPort:
          description: The port of the container of the service registry.
          type: int
          sample: 80
    placementConstraints:
      description: The placement constraints of the service.
      returned: when the service exists
      type: list
      elements: dict
      contains:
        type:
          description: The type of constraint, V(distinctInstance) or V(memberOf).
          type: str
          sample: "memberOf"
        expression:
          description: The cluster query language expression applied to the constraint.
          type: str
          sample: "attribute:flavor==test"
    placementStrategy:
      description: The placement strategy of the service.
      returned: when the service exists
      type: list
      elements: dict
      contains:
        type:
          description: The type of placement strategy, V(random), V(spread) or V(binpack).
          type: str
          sample: "binpack"
        field:
          description: The field the placement strategy is applied against.
          type: str
          sample: "memory"
    networkConfiguration:
      description: The network configuration of the service.
      returned: when the service uses the V(awsvpc) network mode
      type: dict
      contains:
        awsvpcConfiguration:
          description: The VPC subnets and security groups associated with the tasks of the service.
          type: dict
          contains:
            subnets:
              description: The IDs of the subnets.
              type: list
              elements: str
              sample: ["subnet-abcd1234"]
            securityGroups:
              description: The IDs of the security groups.
              type: list
              elements: str
              sample: ["sg-aaaa1111"]
            assignPublicIp:
              description: Whether the tasks receive a public IP address, V(ENABLED) or V(DISABLED).
              type: str
              sample: "DISABLED"
    healthCheckGracePeriodSeconds:
      description: The period of time, in seconds, that ECS ignores unhealthy load balancer health checks after a task has first started.
      returned: when the service exists
      type: int
      sample: 0
    schedulingStrategy:
      description: The scheduling strategy of the service, V(REPLICA) or V(DAEMON).
      returned: when the service exists
      type: str
      sample: "REPLICA"
    deploymentController:
      description: The deployment controller of the service.
      returned: when the service exists
      type: dict
      contains:
        type:
          description: The deployment controller type, V(ECS), V(CODE_DEPLOY) or V(EXTERNAL).
          type: str
          sample: "ECS"
    tags:
      description: The tags of the service.
      returned: when the service exists or is created in check mode
      type: dict
      sample:
        Environment: "production"
    enableECSManagedTags:
      description: Whether the tags of the tasks are managed by ECS.
      returned: when the service exists
      type: bool
      sample: false
    propagateTags:
      description: The source the tags are propagated from to the tasks, V(TASK_DEFINITION), V(SERVICE) or V(NONE).
      returned: when the service exists
      type: str
      sample: "NONE"
    enableExecuteCommand:
      description: Whether the execute command functionality is enabled for the containers of the tasks.
      returned: when the service exists
      type: bool
      sample: false
    availabilityZoneRebalancing:
      description: Whether Availability Zone rebalancing is enabled for the service, V(ENABLED) or V(DISABLED).
      returned: when the service exists and botocore supports it
      type: str
      sample: "ENABLED"
ansible_facts:
  description:
    - The service as it was before the deletion, without its deployments and events.
    - The keys of the service are set as facts, for example C(serviceName).
  returned: when O(state=absent) and the service exists
  type: dict
  sample:
    serviceName: "my-service"
    status: "ACTIVE"
msg:
  description: A description of what was done or, in check mode, of what would have been done.
  returned: always
  type: str
  sample: "Created service my-service."
"""

from typing import Any
from typing import Dict
from typing import List
from typing import Optional
from typing import Tuple

try:
    import botocore
except ImportError:
    pass  # caught by AnsibleAWSModule

from ansible.module_utils.common.dict_transformations import snake_dict_to_camel_dict

from ansible_collections.amazon.aws.plugins.module_utils.exceptions import AnsibleAWSError
from ansible_collections.amazon.aws.plugins.module_utils.tagging import ansible_dict_to_boto3_tag_list
from ansible_collections.amazon.aws.plugins.module_utils.transformation import map_complex_type
from ansible_collections.amazon.aws.plugins.module_utils.transformation import scrub_none_parameters

from ansible_collections.community.aws.plugins.module_utils.ecs import create_service
from ansible_collections.community.aws.plugins.module_utils.ecs import delete_service
from ansible_collections.community.aws.plugins.module_utils.ecs import get_security_group_ids
from ansible_collections.community.aws.plugins.module_utils.ecs import get_service
from ansible_collections.community.aws.plugins.module_utils.ecs import update_service
from ansible_collections.community.aws.plugins.module_utils.ecs import wait_for_service
from ansible_collections.community.aws.plugins.module_utils.modules import AnsibleCommunityAWSModule as AnsibleAWSModule

DEPLOYMENT_CONTROLLER_TYPE_MAP = {
    "type": "str",
}

DEPLOYMENT_CONFIGURATION_TYPE_MAP = {
    "maximum_percent": "int",
    "minimum_healthy_percent": "int",
    "deployment_circuit_breaker": "dict",
}


def _fail(module, msg: str, service: Optional[Dict[str, Any]] = None) -> None:
    module.fail_json(msg=msg, changed=False, service=service or {})


def _summarise(module, changes: List[str]) -> str:
    name = module.params["name"]
    if not changes:
        return f"No changes needed for service {name}."
    text = ", ".join(changes)
    if module.check_mode:
        return f"Check mode: would have {text}."
    return f"{text[0].upper()}{text[1:]}."


def _controller_type(service: Dict[str, Any]) -> str:
    return service.get("deploymentController", {}).get("type", "ECS")


def _load_balancers(module) -> List[Dict[str, Any]]:
    """The requested load balancers, with the container ports as integers."""
    return [
        dict(load_balancer, containerPort=int(load_balancer["containerPort"]))
        if "containerPort" in load_balancer
        else dict(load_balancer)
        for load_balancer in module.params["load_balancers"]
    ]


def _network_configuration(module) -> Optional[Dict[str, Any]]:
    config = module.params["network_configuration"]
    if not config:
        return None
    if config["subnets"] is None:
        _fail(module, "Network configuration must include subnets")

    result: Dict[str, Any] = dict(subnets=config["subnets"])
    if config["security_groups"] is not None:
        groups = config["security_groups"]
        if any(not group.startswith("sg-") for group in groups):
            groups = get_security_group_ids(module.client("ec2"), result["subnets"][0], groups)
        result["securityGroups"] = groups
    if config["assign_public_ip"] is not None:
        result["assignPublicIp"] = "ENABLED" if config["assign_public_ip"] else "DISABLED"
    return dict(awsvpcConfiguration=result)


def _camel_list(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return [snake_dict_to_camel_dict(scrub_none_parameters(item)) for item in items]


def _deployment_configuration(module) -> Dict[str, Any]:
    configuration = map_complex_type(module.params["deployment_configuration"], DEPLOYMENT_CONFIGURATION_TYPE_MAP)
    return snake_dict_to_camel_dict(configuration)


def _deployment_controller(module) -> Dict[str, Any]:
    controller = map_complex_type(module.params["deployment_controller"], DEPLOYMENT_CONTROLLER_TYPE_MAP)
    return snake_dict_to_camel_dict(controller)


def _service_registries(module) -> List[Dict[str, Any]]:
    return [snake_dict_to_camel_dict(registry) for registry in module.params["service_registries"]]


def _placement_matches(
    requested: List[Dict[str, Any]], current: List[Dict[str, Any]], purge: bool, ordered: bool
) -> bool:
    """Whether the placement constraints or strategy of the service are the requested ones.

    Nothing requested only differs from a service that has some when purging.
    """
    if not requested:
        return not (purge and current)

    # ECS may change the case of the values, e.g. the binpack field "memory" is returned as "MEMORY".
    def normalise(items: List[Dict[str, Any]]) -> List[Tuple[str, str, str]]:
        rules = [
            (item.get("type", "").lower(), (item.get("field") or "").lower(), item.get("expression") or "")
            for item in items
        ]
        return rules if ordered else sorted(rules)

    return normalise(_camel_list(requested)) == normalise(current)


def _service_matches(module, service: Dict[str, Any], load_balancers: List[Dict[str, Any]]) -> bool:
    """Whether the existing service already has the requested configuration."""
    params = module.params

    # AWS returns the ARN of the task definition (arn:aws:ecs:eu-central-1:123456789:task-definition/nginx:3),
    # but the user only gives the family and the revision (nginx:3).
    if params["task_definition"] != service["taskDefinition"].split("/")[-1]:
        if _controller_type(service) != "CODE_DEPLOY":
            return False

    if params["health_check_grace_period_seconds"]:
        if params["health_check_grace_period_seconds"] != service.get("healthCheckGracePeriodSeconds"):
            return False

    if load_balancers != service.get("loadBalancers", []):
        return False

    if (params["propagate_tags"] or "NONE") != service.get("propagateTags", "NONE"):
        return False

    if service.get("tags", {}) != (params["tags"] or {}):
        return False

    if (params["enable_execute_command"] or False) != service.get("enableExecuteCommand", False):
        return False

    # Constraints have no order, the strategy rules are applied in order.
    if not _placement_matches(
        params["placement_constraints"],
        service.get("placementConstraints", []),
        params["purge_placement_constraints"],
        ordered=False,
    ):
        return False
    if not _placement_matches(
        params["placement_strategy"],
        service.get("placementStrategy", []),
        params["purge_placement_strategy"],
        ordered=True,
    ):
        return False

    # The DAEMON scheduling strategy returns a desired count equal to the number of instances running.
    if params["scheduling_strategy"] != "DAEMON":
        if (params["desired_count"] or 0) != service["desiredCount"]:
            return False

    return True


def _check_update_allowed(
    module, service: Dict[str, Any], load_balancers: List[Dict[str, Any]], service_registries: List[Dict[str, Any]]
) -> None:
    """Fails when the requested configuration cannot be applied to an existing service."""
    params = module.params

    if params["scheduling_strategy"] and service["schedulingStrategy"] != params["scheduling_strategy"]:
        _fail(module, "It is not possible to update the scheduling strategy of an existing service", service)

    if params["service_registries"] and service.get("serviceRegistries", []) != service_registries:
        _fail(module, "It is not possible to update the service registries of an existing service", service)

    if params["capacity_provider_strategy"] and "launchType" in service:
        _fail(
            module,
            "It is not possible to change an existing service from launch_type to capacity_provider_strategy.",
            service,
        )

    if params["launch_type"] and "capacityProviderStrategy" in service:
        _fail(
            module,
            "It is not possible to change an existing service from capacity_provider_strategy to launch_type.",
            service,
        )

    # Fails if the deployment controller is not CODE_DEPLOY or ECS
    if service.get("loadBalancers", []) != load_balancers and _controller_type(service) not in ["CODE_DEPLOY", "ECS"]:
        _fail(module, "It is not possible to update the load balancers of an existing service", service)

    if params["propagate_tags"] and params["propagate_tags"] != service.get("propagateTags"):
        _fail(module, "It is not currently supported to enable propagation tags of an existing service", service)

    if params["tags"] and service.get("tags", {}) != params["tags"]:
        _fail(module, "It is not currently supported to change tags of an existing service", service)


def _create_params(module, load_balancers: List[Dict[str, Any]]) -> Dict[str, Any]:
    params = module.params
    request: Dict[str, Any] = dict(cluster=params["cluster"])

    for key, value in dict(
        taskDefinition=params["task_definition"],
        clientToken=params["client_token"],
        role=params["role"],
        launchType=params["launch_type"],
        platformVersion=params["platform_version"],
        propagateTags=params["propagate_tags"],
        schedulingStrategy=params["scheduling_strategy"],
        deploymentController=_deployment_controller(module),
        deploymentConfiguration=_deployment_configuration(module),
        networkConfiguration=_network_configuration(module),
        serviceRegistries=_service_registries(module),
        capacityProviderStrategy=_camel_list(params["capacity_provider_strategy"]),
        placementConstraints=_camel_list(params["placement_constraints"]),
        placementStrategy=_camel_list(params["placement_strategy"]),
        loadBalancers=load_balancers,
    ).items():
        if value:
            request[key] = value

    if params["desired_count"] is not None:
        request["desiredCount"] = params["desired_count"]
    # The health check grace period is only accepted together with a load balancer.
    if load_balancers and params["health_check_grace_period_seconds"] is not None:
        request["healthCheckGracePeriodSeconds"] = params["health_check_grace_period_seconds"]
    if params["tags"]:
        request["tags"] = ansible_dict_to_boto3_tag_list(params["tags"], "key", "value")
    if params["enable_execute_command"]:
        request["enableExecuteCommand"] = params["enable_execute_command"]
    return request


def _update_params(
    module, service: Dict[str, Any], load_balancers: List[Dict[str, Any]], controller_type: str
) -> Dict[str, Any]:
    params = module.params
    request: Dict[str, Any] = dict(cluster=params["cluster"])

    # The task definition of a CODE_DEPLOY service is managed by CodeDeploy.
    if controller_type != "CODE_DEPLOY":
        task_definition = params["task_definition"]
        if task_definition is None and params["force_new_deployment"]:
            task_definition = service["taskDefinition"]
        if task_definition:
            request["taskDefinition"] = task_definition
        network_configuration = _network_configuration(module)
        if network_configuration:
            request["networkConfiguration"] = network_configuration

    deployment_configuration = _deployment_configuration(module)
    if deployment_configuration:
        request["deploymentConfiguration"] = deployment_configuration

    constraints = _camel_list(params["placement_constraints"])
    if constraints:
        request["placementConstraints"] = constraints
    elif params["purge_placement_constraints"]:
        request["placementConstraints"] = []

    strategy = _camel_list(params["placement_strategy"])
    if strategy:
        request["placementStrategy"] = strategy
    elif params["purge_placement_strategy"]:
        request["placementStrategy"] = []

    capacity_provider_strategy = _camel_list(params["capacity_provider_strategy"])
    if capacity_provider_strategy:
        request["capacityProviderStrategy"] = capacity_provider_strategy
    if params["force_new_deployment"]:
        request["forceNewDeployment"] = True
    if params["health_check_grace_period_seconds"] is not None:
        request["healthCheckGracePeriodSeconds"] = params["health_check_grace_period_seconds"]
    if params["desired_count"] is not None:
        request["desiredCount"] = params["desired_count"]
    if params["enable_execute_command"] is not None:
        request["enableExecuteCommand"] = params["enable_execute_command"]
    if load_balancers and controller_type == "ECS":
        request["loadBalancers"] = load_balancers
    return request


def _ecs_service_status_check(client, module, service: Optional[Dict[str, Any]]) -> None:
    """Exits or fails early when the status of the service does not allow the requested state."""
    if service is None or module.params["state"] == "deleting":
        return

    name = module.params["name"]
    status = service.get("status")
    if module.params["state"] == "present":
        if status == "DRAINING":
            _fail(module, f"Service {name} is DRAINING. Try again once the service is INACTIVE.", service)
        return

    if status in ("INACTIVE", "DRAINING"):
        if status == "DRAINING" and module.params["wait"] and not module.check_mode:
            wait_for_service(
                client, module.params["cluster"], name, "inactive", module.params["delay"], module.params["repeat"]
            )
        facts = {key: value for key, value in service.items() if key not in ("deployments", "events")}
        module.exit_json(
            changed=False,
            msg=f"Service {name} is already {status}.",
            service=service,
            ansible_facts=facts,
        )


def _create_service(client, module, load_balancers: List[Dict[str, Any]]) -> None:
    name = module.params["name"]
    request = _create_params(module, load_balancers)
    if module.check_mode:
        service = dict(serviceName=name, tags=module.params["tags"] or {})
        if module.params["task_definition"]:
            service["taskDefinition"] = module.params["task_definition"]
        if module.params["desired_count"] is not None:
            service["desiredCount"] = module.params["desired_count"]
        module.exit_json(changed=True, msg=_summarise(module, [f"created service {name}"]), service=service)

    response = create_service(client, name, request)
    service = get_service(client, module.params["cluster"], name) or response
    module.exit_json(changed=True, msg=_summarise(module, [f"created service {name}"]), service=service)


def _update_service(client, module, service: Dict[str, Any], load_balancers: List[Dict[str, Any]]) -> None:
    name = module.params["name"]
    _check_update_allowed(module, service, load_balancers, _service_registries(module))
    changes = [f"updated service {name}"]
    if module.check_mode:
        module.exit_json(changed=True, msg=_summarise(module, changes), service=service)

    request = _update_params(module, service, load_balancers, _controller_type(service))
    response = update_service(client, name, request)
    service = get_service(client, module.params["cluster"], name) or response
    module.exit_json(changed=True, msg=_summarise(module, changes), service=service)


def ensure_present(client, module, service: Optional[Dict[str, Any]]) -> None:
    load_balancers = _load_balancers(module)

    # An INACTIVE service is deleted: the same name can be used again.
    if service is None or service.get("status") == "INACTIVE":
        _create_service(client, module, load_balancers)
    elif module.params["force_new_deployment"] or not _service_matches(module, service, load_balancers):
        _update_service(client, module, service, load_balancers)
    else:
        module.exit_json(changed=False, msg=_summarise(module, []), service=service)


def ensure_absent(client, module, service: Optional[Dict[str, Any]]) -> None:
    name = module.params["name"]
    if service is None:
        module.exit_json(changed=False, msg=f"Service {name} does not exist.", service={})

    facts = {key: value for key, value in service.items() if key not in ("deployments", "events")}
    if module.check_mode:
        module.exit_json(
            changed=True,
            msg=f"Check mode: would have deleted service {name}.",
            service=service,
            ansible_facts=facts,
        )

    delete_service(client, module.params["cluster"], name, module.params["force_deletion"])
    if module.params["wait"]:
        wait_for_service(
            client, module.params["cluster"], name, "inactive", module.params["delay"], module.params["repeat"]
        )
    module.exit_json(changed=True, msg=f"Deleted service {name}.", service=service, ansible_facts=facts)


def wait_for_service_deletion(client, module, service: Optional[Dict[str, Any]]) -> None:
    name = module.params["name"]
    if service is None:
        _fail(module, f"Service {name} not found.")
    if service.get("status") == "INACTIVE":
        module.exit_json(changed=False, msg=f"Service {name} is already INACTIVE.", service=service)

    wait_for_service(
        client, module.params["cluster"], name, "inactive", module.params["delay"], module.params["repeat"]
    )
    service = get_service(client, module.params["cluster"], name) or service
    module.exit_json(changed=True, msg=f"Service {name} is now INACTIVE.", service=service)


def main() -> None:
    argument_spec = dict(
        state=dict(required=True, choices=["present", "absent", "deleting"]),
        name=dict(required=True, type="str", aliases=["service"]),
        cluster=dict(required=False, type="str", default="default"),
        task_definition=dict(required=False, type="str"),
        load_balancers=dict(required=False, default=[], type="list", elements="dict"),
        desired_count=dict(required=False, type="int"),
        client_token=dict(required=False, default="", type="str", no_log=False),
        role=dict(required=False, default="", type="str"),
        delay=dict(required=False, type="int", default=10),
        repeat=dict(required=False, type="int", default=10),
        force_new_deployment=dict(required=False, default=False, type="bool"),
        force_deletion=dict(required=False, default=False, type="bool"),
        deployment_controller=dict(required=False, default={}, type="dict"),
        deployment_configuration=dict(required=False, default={}, type="dict"),
        wait=dict(required=False, default=False, type="bool"),
        placement_constraints=dict(
            required=False,
            default=[],
            type="list",
            elements="dict",
            options=dict(type=dict(type="str"), expression=dict(required=False, type="str")),
        ),
        purge_placement_constraints=dict(required=False, default=False, type="bool"),
        placement_strategy=dict(
            required=False,
            default=[],
            type="list",
            elements="dict",
            options=dict(
                type=dict(type="str"),
                field=dict(type="str"),
            ),
        ),
        purge_placement_strategy=dict(required=False, default=False, type="bool"),
        health_check_grace_period_seconds=dict(required=False, type="int"),
        network_configuration=dict(
            required=False,
            type="dict",
            options=dict(
                subnets=dict(type="list", elements="str"),
                security_groups=dict(type="list", elements="str"),
                assign_public_ip=dict(type="bool"),
            ),
        ),
        launch_type=dict(required=False, choices=["EC2", "FARGATE"]),
        platform_version=dict(required=False, type="str"),
        service_registries=dict(required=False, type="list", default=[], elements="dict"),
        scheduling_strategy=dict(required=False, choices=["DAEMON", "REPLICA"]),
        capacity_provider_strategy=dict(
            required=False,
            type="list",
            default=[],
            elements="dict",
            options=dict(
                capacity_provider=dict(type="str"),
                weight=dict(type="int"),
                base=dict(type="int"),
            ),
        ),
        propagate_tags=dict(required=False, choices=["TASK_DEFINITION", "SERVICE"]),
        tags=dict(required=False, type="dict"),
        enable_execute_command=dict(required=False, type="bool"),
    )

    module = AnsibleAWSModule(
        argument_spec=argument_spec,
        supports_check_mode=True,
        required_if=[("launch_type", "FARGATE", ["network_configuration"])],
        required_together=[["load_balancers", "role"]],
        mutually_exclusive=[["launch_type", "capacity_provider_strategy"]],
    )

    if module.params["state"] == "present":
        if module.params["scheduling_strategy"] == "REPLICA" and module.params["desired_count"] is None:
            _fail(module, "state is present, scheduling_strategy is REPLICA; missing desired_count")
        if module.params["task_definition"] is None and not module.params["force_new_deployment"]:
            _fail(module, "Either task_definition or force_new_deployment is required when status is present.")

    if len(module.params["capacity_provider_strategy"]) > 6:
        _fail(module, "AWS allows a maximum of six capacity providers in the strategy.")

    try:
        client = module.client("ecs")
        service = get_service(client, module.params["cluster"], module.params["name"])
        _ecs_service_status_check(client, module, service)
        if module.params["state"] == "present":
            ensure_present(client, module, service)
        elif module.params["state"] == "absent":
            ensure_absent(client, module, service)
        else:
            wait_for_service_deletion(client, module, service)
    except (botocore.exceptions.ClientError, botocore.exceptions.BotoCoreError) as e:
        module.fail_json_aws(e, msg="Failed to connect to AWS.")
    except AnsibleAWSError as e:
        module.fail_json_aws_error(e)


if __name__ == "__main__":
    main()
