# Copyright: Contributors to the Ansible project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from unittest.mock import MagicMock
from unittest.mock import patch

import botocore
import pytest

from ansible_collections.community.aws.plugins.module_utils import ecs

NAME = "my-cluster"
ARN = "arn:aws:ecs:eu-west-1:123456789012:cluster/my-cluster"


def _client_error(code):
    return botocore.exceptions.ClientError({"Error": {"Code": code, "Message": code}}, "operation")


def test_get_cluster_found_converts_tags():
    client = MagicMock()
    client.describe_clusters.return_value = {
        "clusters": [{"clusterName": NAME, "tags": [{"key": "Env", "value": "prod"}]}],
        "failures": [],
    }

    assert ecs.get_cluster(client, NAME) == {"clusterName": NAME, "tags": {"Env": "prod"}}
    client.describe_clusters.assert_called_once_with(clusters=[NAME], include=["TAGS"])


def test_get_cluster_without_tags():
    client = MagicMock()
    client.describe_clusters.return_value = {"clusters": [{"clusterName": NAME}], "failures": []}

    assert ecs.get_cluster(client, NAME)["tags"] == {}


def test_get_cluster_missing_failure():
    client = MagicMock()
    client.describe_clusters.return_value = {"clusters": [], "failures": [{"arn": ARN, "reason": "MISSING"}]}

    assert ecs.get_cluster(client, NAME) is None


def test_get_cluster_unknown_failure():
    client = MagicMock()
    client.describe_clusters.return_value = {"clusters": [], "failures": [{"arn": ARN, "reason": "OTHER"}]}

    with pytest.raises(ecs.AnsibleEcsError, match="Unknown problem describing cluster"):
        ecs.get_cluster(client, NAME)


def test_get_cluster_not_found_exception_returns_none():
    client = MagicMock()
    client.describe_clusters.side_effect = _client_error("ClusterNotFoundException")

    assert ecs.get_cluster(client, NAME) is None


def test_get_cluster_error():
    client = MagicMock()
    client.describe_clusters.side_effect = _client_error("AccessDeniedException")

    with pytest.raises(ecs.AnsibleEcsError):
        ecs.get_cluster(client, NAME)


def test_create_cluster():
    client = MagicMock()
    client.create_cluster.return_value = {"cluster": {"clusterName": NAME}}

    assert ecs.create_cluster(client, clusterName=NAME) == {"clusterName": NAME}
    client.create_cluster.assert_called_once_with(clusterName=NAME)


def test_update_cluster_capacity_providers():
    client = MagicMock()
    client.put_cluster_capacity_providers.return_value = {"cluster": {"clusterName": NAME}}
    strategy = [{"capacityProvider": "FARGATE", "weight": 1, "base": 0}]

    assert ecs.update_cluster_capacity_providers(client, NAME, ["FARGATE"], strategy) == {"clusterName": NAME}
    client.put_cluster_capacity_providers.assert_called_once_with(
        cluster=NAME, capacityProviders=["FARGATE"], defaultCapacityProviderStrategy=strategy
    )


def test_delete_cluster():
    client = MagicMock()

    assert ecs.delete_cluster(client, NAME) is True
    client.delete_cluster.assert_called_once_with(cluster=NAME)


def test_delete_cluster_missing():
    client = MagicMock()
    client.delete_cluster.side_effect = _client_error("ClusterNotFoundException")

    assert ecs.delete_cluster(client, NAME) is False


def test_delete_cluster_with_services_fails():
    client = MagicMock()
    client.delete_cluster.side_effect = _client_error("ClusterContainsServicesException")

    with pytest.raises(ecs.AnsibleEcsError, match="delete cluster my-cluster"):
        ecs.delete_cluster(client, NAME)


def test_tag_and_untag_cluster():
    client = MagicMock()

    ecs.tag_cluster(client, ARN, {"Env": "prod"})
    ecs.untag_cluster(client, ARN, ["Team"])

    client.tag_resource.assert_called_once_with(resourceArn=ARN, tags=[{"key": "Env", "value": "prod"}])
    client.untag_resource.assert_called_once_with(resourceArn=ARN, tagKeys=["Team"])


@pytest.mark.parametrize("func,args", [(ecs.tag_cluster, ({"a": "b"},)), (ecs.untag_cluster, (["a"],))])
def test_tag_wrappers_error(func, args):
    client = MagicMock()
    client.tag_resource.side_effect = _client_error("AccessDeniedException")
    client.untag_resource.side_effect = _client_error("AccessDeniedException")

    with pytest.raises(ecs.AnsibleEcsError):
        func(client, ARN, *args)


SERVICE = "my-service"
SERVICE_ARN = "arn:aws:ecs:eu-west-1:123456789012:service/my-cluster/my-service"


def test_stringify_service_timestamps():
    service = {
        "createdAt": 1,
        "deployments": [{"createdAt": 2, "updatedAt": 3, "id": "d"}],
        "events": [{"createdAt": 4}],
    }

    assert ecs.stringify_service_timestamps(service) == {
        "createdAt": "1",
        "deployments": [{"createdAt": "2", "updatedAt": "3", "id": "d"}],
        "events": [{"createdAt": "4"}],
    }


@pytest.mark.parametrize("lookup", [SERVICE, SERVICE_ARN])
def test_get_service_found_converts_tags(lookup):
    client = MagicMock()
    client.describe_services.return_value = {
        "services": [{"serviceName": SERVICE, "serviceArn": SERVICE_ARN, "tags": [{"key": "Env", "value": "prod"}]}],
        "failures": [],
    }

    assert ecs.get_service(client, NAME, lookup)["tags"] == {"Env": "prod"}
    client.describe_services.assert_called_once_with(cluster=NAME, services=[lookup], include=["TAGS"])


def test_get_service_not_in_response():
    client = MagicMock()
    client.describe_services.return_value = {"services": [{"serviceName": "other"}], "failures": []}

    assert ecs.get_service(client, NAME, SERVICE) is None


@pytest.mark.parametrize("error", ["ClusterNotFoundException", "ServiceNotFoundException"])
def test_get_service_missing_exception(error):
    client = MagicMock()
    client.describe_services.side_effect = _client_error(error)

    assert ecs.get_service(client, NAME, SERVICE) is None


def test_get_service_missing_failure():
    client = MagicMock()
    client.describe_services.return_value = {"services": [], "failures": [{"arn": SERVICE_ARN, "reason": "MISSING"}]}

    assert ecs.get_service(client, NAME, SERVICE) is None


def test_get_service_unknown_failure():
    client = MagicMock()
    client.describe_services.return_value = {"services": [], "failures": [{"arn": SERVICE_ARN, "reason": "OTHER"}]}

    with pytest.raises(ecs.AnsibleEcsError, match="Unknown problem describing service my-service"):
        ecs.get_service(client, NAME, SERVICE)


def test_get_service_error():
    client = MagicMock()
    client.describe_services.side_effect = _client_error("AccessDeniedException")

    with pytest.raises(ecs.AnsibleEcsError):
        ecs.get_service(client, NAME, SERVICE)


@pytest.mark.parametrize("cluster,expected", [(NAME, {"cluster": NAME}), (None, {})])
def test_list_services(cluster, expected):
    client = MagicMock()
    paginator = client.get_paginator.return_value
    paginator.paginate.return_value.build_full_result.return_value = {"serviceArns": [SERVICE_ARN]}

    assert ecs.list_services(client, cluster) == [SERVICE_ARN]
    paginator.paginate.assert_called_once_with(**expected)


def test_list_services_missing_cluster_and_error():
    client = MagicMock()
    paginator = client.get_paginator.return_value
    paginator.paginate.return_value.build_full_result.side_effect = _client_error("ClusterNotFoundException")
    assert ecs.list_services(client, NAME) == []

    paginator.paginate.return_value.build_full_result.side_effect = _client_error("AccessDeniedException")
    with pytest.raises(ecs.AnsibleEcsError):
        ecs.list_services(client, NAME)


@pytest.mark.parametrize("cluster,expected", [(NAME, {"cluster": NAME}), (None, {})])
def test_describe_services(cluster, expected):
    client = MagicMock()
    client.describe_services.return_value = {
        "services": [{"serviceName": SERVICE}],
        "failures": [{"reason": "MISSING"}],
    }

    assert ecs.describe_services(client, cluster, [SERVICE]) == ([{"serviceName": SERVICE}], [{"reason": "MISSING"}])
    client.describe_services.assert_called_once_with(services=[SERVICE], **expected)


def test_describe_services_missing_cluster_and_error():
    client = MagicMock()
    client.describe_services.side_effect = _client_error("ClusterNotFoundException")
    assert ecs.describe_services(client, NAME, [SERVICE]) == ([], [])

    client.describe_services.side_effect = _client_error("AccessDeniedException")
    with pytest.raises(ecs.AnsibleEcsError):
        ecs.describe_services(client, NAME, [SERVICE])


def test_create_and_update_service():
    client = MagicMock()
    client.create_service.return_value = {"service": {"serviceName": SERVICE}}
    client.update_service.return_value = {"service": {"serviceName": SERVICE}}

    assert ecs.create_service(client, SERVICE, {"cluster": NAME}) == {"serviceName": SERVICE}
    assert ecs.update_service(client, SERVICE, {"cluster": NAME}) == {"serviceName": SERVICE}
    client.create_service.assert_called_once_with(serviceName=SERVICE, cluster=NAME)
    client.update_service.assert_called_once_with(service=SERVICE, cluster=NAME)


@pytest.mark.parametrize("func", [ecs.create_service, ecs.update_service])
def test_create_and_update_service_error(func):
    client = MagicMock()
    client.create_service.side_effect = _client_error("InvalidParameterException")
    client.update_service.side_effect = _client_error("InvalidParameterException")

    with pytest.raises(ecs.AnsibleEcsError, match="service my-service"):
        func(client, SERVICE, {})


def test_delete_service():
    client = MagicMock()

    assert ecs.delete_service(client, NAME, SERVICE, True) is True
    client.delete_service.assert_called_once_with(cluster=NAME, service=SERVICE, force=True)


def test_delete_service_missing_and_error():
    client = MagicMock()
    client.delete_service.side_effect = _client_error("ServiceNotFoundException")
    assert ecs.delete_service(client, NAME, SERVICE, False) is False

    client.delete_service.side_effect = _client_error("AccessDeniedException")
    with pytest.raises(ecs.AnsibleEcsError, match="delete service my-service"):
        ecs.delete_service(client, NAME, SERVICE, False)


def test_wait_for_service():
    client = MagicMock()

    ecs.wait_for_service(client, NAME, SERVICE, "inactive", 5, 3)

    client.get_waiter.assert_called_once_with("services_inactive")
    client.get_waiter.return_value.wait.assert_called_once_with(
        cluster=NAME, services=[SERVICE], WaiterConfig={"Delay": 5, "MaxAttempts": 3}
    )


def test_wait_for_service_timeout():
    client = MagicMock()
    client.get_waiter.return_value.wait.side_effect = botocore.exceptions.WaiterError(
        "services_inactive", "Max attempts exceeded", {}
    )

    with pytest.raises(ecs.AnsibleEcsError, match="wait for service my-service to be inactive"):
        ecs.wait_for_service(client, NAME, SERVICE, "inactive", 5, 3)


def test_get_security_group_ids():
    ec2 = MagicMock()
    ec2.describe_subnets.return_value = {"Subnets": [{"VpcId": "vpc-1"}]}

    with patch.object(ecs, "get_ec2_security_group_ids_from_names", return_value=["sg-1"]) as lookup:
        assert ecs.get_security_group_ids(ec2, "subnet-1", ["web"]) == ["sg-1"]

    ec2.describe_subnets.assert_called_once_with(SubnetIds=["subnet-1"])
    lookup.assert_called_once_with(["web"], ec2, "vpc-1")


def test_get_security_group_ids_error():
    ec2 = MagicMock()
    ec2.describe_subnets.side_effect = _client_error("InvalidSubnetID.NotFound")

    with pytest.raises(ecs.AnsibleEcsError, match="security groups"):
        ecs.get_security_group_ids(ec2, "subnet-1", ["web"])
