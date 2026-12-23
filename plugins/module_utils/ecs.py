# Copyright: Contributors to the Ansible project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from typing import Any
from typing import Callable
from typing import Dict
from typing import List
from typing import Optional
from typing import Tuple

from ansible_collections.amazon.aws.plugins.module_utils.botocore import is_boto3_error_code
from ansible_collections.amazon.aws.plugins.module_utils.ec2 import get_ec2_security_group_ids_from_names
from ansible_collections.amazon.aws.plugins.module_utils.errors import AWSErrorHandler
from ansible_collections.amazon.aws.plugins.module_utils.exceptions import AnsibleAWSError
from ansible_collections.amazon.aws.plugins.module_utils.retries import AWSRetry
from ansible_collections.amazon.aws.plugins.module_utils.tagging import ansible_dict_to_boto3_tag_list
from ansible_collections.amazon.aws.plugins.module_utils.tagging import boto3_tag_list_to_ansible_dict


class AnsibleEcsError(AnsibleAWSError):
    pass


class EcsErrorHandler(AWSErrorHandler):
    _CUSTOM_EXCEPTION = AnsibleEcsError

    @classmethod
    def _is_missing(cls) -> Callable:
        return is_boto3_error_code(["ClusterNotFoundException", "ServiceNotFoundException"])


@EcsErrorHandler.list_error_handler("describe cluster {name}", None)
@AWSRetry.jittered_backoff()
def get_cluster(client, name: str) -> Optional[Dict[str, Any]]:
    """Returns the cluster, with its tags as a dict, or None when it does not exist."""
    response = client.describe_clusters(clusters=[name], include=["TAGS"])
    unexpected = [failure for failure in response.get("failures", []) if failure.get("reason") != "MISSING"]
    if unexpected:
        raise AnsibleEcsError(message=f"Unknown problem describing cluster {name}: {unexpected}")
    clusters = response.get("clusters", [])
    if not clusters:
        return None
    cluster = clusters[0]
    cluster["tags"] = boto3_tag_list_to_ansible_dict(cluster.get("tags", []), "key", "value")
    return cluster


@EcsErrorHandler.common_error_handler("create cluster")
def create_cluster(client, **params: Any) -> Dict[str, Any]:
    return client.create_cluster(**params)["cluster"]


@EcsErrorHandler.common_error_handler("update capacity providers of cluster {name}")
@AWSRetry.jittered_backoff(catch_extra_error_codes=["UpdateInProgressException"], retries=10, delay=3)
def update_cluster_capacity_providers(
    client, name: str, capacity_providers: List[str], default_capacity_provider_strategy: List[Dict[str, Any]]
) -> Dict[str, Any]:
    return client.put_cluster_capacity_providers(
        cluster=name,
        capacityProviders=capacity_providers,
        defaultCapacityProviderStrategy=default_capacity_provider_strategy,
    )["cluster"]


@EcsErrorHandler.deletion_error_handler("delete cluster {name}")
def delete_cluster(client, name: str) -> bool:
    client.delete_cluster(cluster=name)
    return True


@EcsErrorHandler.common_error_handler("tag cluster {arn}")
@AWSRetry.jittered_backoff()
def tag_cluster(client, arn: str, tags: Dict[str, str]) -> None:
    client.tag_resource(resourceArn=arn, tags=ansible_dict_to_boto3_tag_list(tags, "key", "value"))


@EcsErrorHandler.common_error_handler("untag cluster {arn}")
@AWSRetry.jittered_backoff()
def untag_cluster(client, arn: str, tag_keys: List[str]) -> None:
    client.untag_resource(resourceArn=arn, tagKeys=tag_keys)


def stringify_service_timestamps(service: Dict[str, Any]) -> Dict[str, Any]:
    """Converts the datetime values of a service to strings, so that it can be serialised to JSON."""
    if "createdAt" in service:
        service["createdAt"] = str(service["createdAt"])
    for item in service.get("deployments", []) + service.get("events", []):
        for key in ("createdAt", "updatedAt"):
            if key in item:
                item[key] = str(item[key])
    return service


@EcsErrorHandler.list_error_handler("describe service {name}", None)
@AWSRetry.jittered_backoff()
def get_service(client, cluster: str, name: str) -> Optional[Dict[str, Any]]:
    """Returns the service, with its tags as a dict, or None when it does not exist."""
    response = client.describe_services(cluster=cluster, services=[name], include=["TAGS"])
    unexpected = [failure for failure in response.get("failures", []) if failure.get("reason") != "MISSING"]
    if unexpected:
        raise AnsibleEcsError(message=f"Unknown problem describing service {name}: {unexpected}")
    for service in response.get("services", []):
        if name in (service.get("serviceName"), service.get("serviceArn")):
            service["tags"] = boto3_tag_list_to_ansible_dict(service.get("tags", []), "key", "value")
            return stringify_service_timestamps(service)
    return None


@EcsErrorHandler.list_error_handler("list services of cluster {cluster}", [])
@AWSRetry.jittered_backoff()
def list_services(client, cluster: Optional[str] = None) -> List[str]:
    """Returns the ARNs of all the services of the cluster, or of the default cluster when it is not set."""
    params = dict(cluster=cluster) if cluster else dict()
    return client.get_paginator("list_services").paginate(**params).build_full_result()["serviceArns"]


@EcsErrorHandler.list_error_handler("describe services of cluster {cluster}", ([], []))
@AWSRetry.jittered_backoff()
def describe_services(
    client, cluster: Optional[str], names: List[str]
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Returns the services that were found and the failures reported for the others."""
    params = dict(cluster=cluster) if cluster else dict()
    response = client.describe_services(services=names, **params)
    return response.get("services", []), response.get("failures", [])


@EcsErrorHandler.common_error_handler("create service {name}")
def create_service(client, name: str, params: Dict[str, Any]) -> Dict[str, Any]:
    return client.create_service(serviceName=name, **params)["service"]


@EcsErrorHandler.common_error_handler("update service {name}")
def update_service(client, name: str, params: Dict[str, Any]) -> Dict[str, Any]:
    return client.update_service(service=name, **params)["service"]


@EcsErrorHandler.deletion_error_handler("delete service {name}")
def delete_service(client, cluster: str, name: str, force: bool) -> bool:
    client.delete_service(cluster=cluster, service=name, force=force)
    return True


@EcsErrorHandler.common_error_handler("wait for service {name} to be {waiter_name}")
def wait_for_service(client, cluster: str, name: str, waiter_name: str, delay: int, attempts: int) -> None:
    """Waits with the "services_<waiter_name>" waiter, e.g. "inactive" or "stable"."""
    client.get_waiter(f"services_{waiter_name}").wait(
        cluster=cluster,
        services=[name],
        WaiterConfig=dict(Delay=delay, MaxAttempts=attempts),
    )


@EcsErrorHandler.common_error_handler("look up the security groups {names}")
def get_security_group_ids(ec2_client, subnet_id: str, names: List[str]) -> List[str]:
    """Returns the IDs of the security groups with these names, in the VPC of the subnet."""
    vpc_id = ec2_client.describe_subnets(SubnetIds=[subnet_id])["Subnets"][0]["VpcId"]
    return get_ec2_security_group_ids_from_names(names, ec2_client, vpc_id)
