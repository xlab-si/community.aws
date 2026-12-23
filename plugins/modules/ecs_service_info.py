#!/usr/bin/python

# Copyright: Ansible Project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

DOCUMENTATION = r"""
---
module: ecs_service_info
version_added: 1.0.0
short_description: List or describe services in ECS
description:
  - Lists or describes services in ECS.
notes:
  - This module requires the C(ecs:ListServices) and, when O(details=true), the C(ecs:DescribeServices) IAM permissions.
  - A cluster that does not exist is not an error, the module returns no services.
author:
  - "Mark Chance (@Java1Guy)"
  - "Darek Kaczynski (@kaczynskid)"
options:
  details:
    description:
      - Whether to return detailed information about the services, instead of their ARNs.
    required: false
    default: false
    type: bool
  events:
    description:
      - Whether to return the ECS service events.
      - Only has an effect when O(details=true).
    required: false
    default: true
    type: bool
  cluster:
    description:
      - The name or ARN of the cluster in which to list the services.
      - When not set, the default cluster is used.
    required: false
    type: str
  service:
    description:
      - One or more services to get details for, by name or ARN.
      - Only used when O(details=true). When not set, the details of all the services of the cluster are returned.
    required: false
    type: list
    elements: str
    aliases: ["name"]
attributes:
  check_mode:
    description: The module is read-only, so it behaves the same in check mode.
    support: full
  diff_mode:
    description: The module is read-only and does not change anything.
    support: none
seealso:
  - module: community.aws.ecs_service
extends_documentation_fragment:
  - amazon.aws.common.modules
  - amazon.aws.region.modules
  - amazon.aws.boto3
"""

EXAMPLES = r"""
# Note: These examples do not set authentication details, see the AWS Guide for details.

- name: Get the details of a service
  community.aws.ecs_service_info:
    cluster: "test-cluster"
    service: "console-test-service"
    details: true
  register: output

- name: List the ARNs of the services of a cluster
  community.aws.ecs_service_info:
    cluster: "test-cluster"
  register: output
"""

RETURN = r"""
services:
  description:
    - The services of the cluster, or an empty list when there are none.
    - When O(details=false), the ARNs of the services, otherwise the services as described below.
  returned: always
  type: list
  elements: dict
  contains:
    serviceArn:
      description: The ARN that identifies the service.
      type: str
      sample: "arn:aws:ecs:us-east-1:123456789012:service/test-cluster/my-service"
    serviceName:
      description: The name of the service.
      type: str
      sample: "my-service"
    clusterArn:
      description: The ARN of the cluster that hosts the service.
      type: str
      sample: "arn:aws:ecs:us-east-1:123456789012:cluster/test-cluster"
    status:
      description: The status of the service, V(ACTIVE), V(DRAINING) or V(INACTIVE).
      type: str
      sample: "ACTIVE"
    desiredCount:
      description: The desired number of instantiations of the task definition to keep running on the service.
      type: int
      sample: 1
    runningCount:
      description: The number of tasks in the service that are in the V(RUNNING) state.
      type: int
      sample: 1
    pendingCount:
      description: The number of tasks in the service that are in the V(PENDING) state.
      type: int
      sample: 0
    launchType:
      description: The launch type the service uses.
      type: str
      sample: "FARGATE"
    capacityProviderStrategy:
      description: The capacity provider strategy the service uses.
      type: list
      elements: dict
      sample: []
    platformVersion:
      description: The platform version of the service.
      type: str
      sample: "LATEST"
    taskDefinition:
      description: The ARN of the task definition used by the tasks of the service.
      type: str
      sample: "arn:aws:ecs:us-east-1:123456789012:task-definition/my-task:1"
    deploymentConfiguration:
      description: The deployment configuration of the service.
      type: dict
      sample:
        maximumPercent: 200
        minimumHealthyPercent: 100
    deployments:
      description: The deployments of the service.
      type: list
      elements: dict
      sample: []
    events:
      description: The events of the service.
      type: list
      elements: dict
      sample: []
      returned: when O(events=true)
    roleArn:
      description: The ARN of the IAM role associated with the service.
      type: str
      sample: "arn:aws:iam::123456789012:role/ecsServiceRole"
    createdAt:
      description: When the service was created.
      type: str
      sample: "2024-01-01 10:00:00.123000+00:00"
    createdBy:
      description: The ARN of the principal that created the service.
      type: str
      sample: "arn:aws:iam::123456789012:role/admin"
    loadBalancers:
      description: The load balancers of the service.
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
      type: list
      elements: dict
      sample: []
    placementConstraints:
      description: The placement constraints of the service.
      type: list
      elements: dict
      sample: []
    placementStrategy:
      description: The placement strategy of the service.
      type: list
      elements: dict
      sample: []
    networkConfiguration:
      description: The network configuration of the service.
      type: dict
      sample:
        awsvpcConfiguration:
          subnets: ["subnet-abcd1234"]
          securityGroups: ["sg-aaaa1111"]
          assignPublicIp: "DISABLED"
    healthCheckGracePeriodSeconds:
      description: The period of time, in seconds, that ECS ignores unhealthy load balancer health checks after a task has first started.
      type: int
      sample: 0
    schedulingStrategy:
      description: The scheduling strategy of the service, V(REPLICA) or V(DAEMON).
      type: str
      sample: "REPLICA"
    deploymentController:
      description: The deployment controller of the service.
      type: dict
      sample:
        type: "ECS"
    enableECSManagedTags:
      description: Whether the tags of the tasks are managed by ECS.
      type: bool
      sample: false
    propagateTags:
      description: The source the tags are propagated from to the tasks, V(TASK_DEFINITION), V(SERVICE) or V(NONE).
      type: str
      sample: "NONE"
    enableExecuteCommand:
      description: Whether the execute command functionality is enabled for the containers of the tasks.
      type: bool
      sample: false
services_not_running:
  description: The failures reported by ECS for the requested services that could not be described, such as missing services.
  returned: when O(details=true)
  type: list
  elements: dict
  contains:
    arn:
      description: The ARN of the service.
      type: str
      sample: "arn:aws:ecs:us-east-1:123456789012:service/test-cluster/missing-service"
    reason:
      description: The reason for the failure, such as V(MISSING).
      type: str
      sample: "MISSING"
    detail:
      description: Additional details about the failure.
      type: str
      sample: ""
msg:
  description: A description of what was returned.
  returned: always
  type: str
  sample: "Found 1 service."
"""

from typing import Any
from typing import Dict
from typing import Iterator
from typing import List

try:
    import botocore
except ImportError:
    pass  # caught by AnsibleAWSModule

from ansible_collections.amazon.aws.plugins.module_utils.exceptions import AnsibleAWSError

from ansible_collections.community.aws.plugins.module_utils.ecs import describe_services
from ansible_collections.community.aws.plugins.module_utils.ecs import list_services
from ansible_collections.community.aws.plugins.module_utils.ecs import stringify_service_timestamps
from ansible_collections.community.aws.plugins.module_utils.modules import AnsibleCommunityAWSModule as AnsibleAWSModule


def _chunks(items: List[str], size: int) -> Iterator[List[str]]:
    """Yields successive chunks of at most the given size."""
    for i in range(0, len(items), size):
        yield items[i : i + size]  # fmt: skip


def _prepare_service(module, service: Dict[str, Any]) -> Dict[str, Any]:
    if not module.params["events"]:
        service.pop("events", None)
    return stringify_service_timestamps(service)


def main() -> None:
    argument_spec = dict(
        details=dict(type="bool", default=False),
        events=dict(type="bool", default=True),
        cluster=dict(),
        service=dict(type="list", elements="str", aliases=["name"]),
    )

    module = AnsibleAWSModule(argument_spec=argument_spec, supports_check_mode=True)

    try:
        client = module.client("ecs")
        cluster = module.params["cluster"]
        if module.params["details"]:
            names = module.params["service"] or list_services(client, cluster)
            services: List[Any] = []
            services_not_running: List[Dict[str, Any]] = []
            # DescribeServices accepts at most 10 services per call.
            for chunk in _chunks(names, 10):
                found, failures = describe_services(client, cluster, chunk)
                services.extend(_prepare_service(module, service) for service in found)
                services_not_running.extend(failures)
            result = dict(services=services, services_not_running=services_not_running)
        else:
            services = list_services(client, cluster)
            result = dict(services=services)
    except (botocore.exceptions.ClientError, botocore.exceptions.BotoCoreError) as e:
        module.fail_json_aws(e, msg="Failed to connect to AWS.")
    except AnsibleAWSError as e:
        module.fail_json_aws_error(e)

    module.exit_json(changed=False, msg=f"Found {len(services)} service(s).", **result)


if __name__ == "__main__":
    main()
