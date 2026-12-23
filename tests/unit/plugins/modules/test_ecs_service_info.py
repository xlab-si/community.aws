# Copyright: Contributors to the Ansible project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from unittest.mock import MagicMock
from unittest.mock import patch

import botocore
import pytest

from ansible_collections.community.aws.plugins.module_utils.ecs import AnsibleEcsError
from ansible_collections.community.aws.plugins.modules import ecs_service_info

module_name = "ansible_collections.community.aws.plugins.modules.ecs_service_info"

CLUSTER = "my-cluster"


class AnsibleExitJson(Exception):
    def __init__(self, kwargs):
        super().__init__()
        self.kwargs = kwargs


class AnsibleFailJson(AnsibleExitJson):
    pass


def _raise(exc_class):
    def raiser(*args, **kwargs):
        raise exc_class(kwargs)

    return raiser


@pytest.fixture(name="module")
def fixture_module():
    module = MagicMock()
    module.params = dict(details=False, events=True, cluster=CLUSTER, service=None)
    module.exit_json.side_effect = _raise(AnsibleExitJson)
    module.fail_json.side_effect = _raise(AnsibleFailJson)
    with patch(f"{module_name}.AnsibleAWSModule", return_value=module):
        yield module


def _main():
    with pytest.raises(AnsibleExitJson) as exc:
        ecs_service_info.main()
    return exc.value.kwargs


def _arn(i):
    return f"arn:aws:ecs:eu-west-1:123456789012:service/{CLUSTER}/svc-{i}"


def test_chunks():
    assert list(ecs_service_info._chunks(list("abcde"), 2)) == [["a", "b"], ["c", "d"], ["e"]]
    assert not list(ecs_service_info._chunks([], 10))


def test_list_arns(module):
    with patch(f"{module_name}.list_services", return_value=[_arn(1)]) as listing:
        result = _main()

    listing.assert_called_once_with(module.client.return_value, CLUSTER)
    assert result == dict(changed=False, msg="Found 1 service(s).", services=[_arn(1)])


def test_list_arns_none(module):
    with patch(f"{module_name}.list_services", return_value=[]):
        result = _main()
    assert result["services"] == []
    assert "services_not_running" not in result


def test_details_of_named_services(module):
    module.params.update(details=True, service=["a"])
    service = {"serviceName": "a", "createdAt": 1, "events": [{"createdAt": 2}], "deployments": []}
    failure = {"arn": "b", "reason": "MISSING"}
    with patch(f"{module_name}.describe_services", return_value=([service], [failure])) as describe:
        with patch(f"{module_name}.list_services") as listing:
            result = _main()

    listing.assert_not_called()
    describe.assert_called_once_with(module.client.return_value, CLUSTER, ["a"])
    assert result["services"] == [
        {"serviceName": "a", "createdAt": "1", "events": [{"createdAt": "2"}], "deployments": []}
    ]
    assert result["services_not_running"] == [failure]


def test_details_without_events(module):
    module.params.update(details=True, service=["a"], events=False)
    with patch(f"{module_name}.describe_services", return_value=([{"serviceName": "a", "events": []}], [])):
        result = _main()
    assert result["services"] == [{"serviceName": "a"}]


def test_details_of_all_services_in_chunks_of_ten(module):
    module.params["details"] = True
    arns = [_arn(i) for i in range(12)]
    with patch(f"{module_name}.list_services", return_value=arns):
        with patch(f"{module_name}.describe_services", return_value=([{"serviceName": "x"}], [])) as describe:
            result = _main()

    assert [len(call[0][2]) for call in describe.call_args_list] == [10, 2]
    assert len(result["services"]) == 2
    assert result["msg"] == "Found 2 service(s)."


def test_details_missing_cluster_is_empty(module):
    module.params["details"] = True
    with patch(f"{module_name}.list_services", return_value=[]):
        result = _main()
    assert result["services"] == []
    assert result["services_not_running"] == []


def test_boto_error(module):
    module.client.side_effect = botocore.exceptions.ClientError({"Error": {"Code": "X", "Message": "x"}}, "op")
    module.fail_json_aws.side_effect = _raise(AnsibleFailJson)
    with pytest.raises(AnsibleFailJson) as exc:
        ecs_service_info.main()
    assert exc.value.kwargs["msg"] == "Failed to connect to AWS."


def test_ecs_error(module):
    module.fail_json_aws_error.side_effect = _raise(AnsibleFailJson)
    with patch(f"{module_name}.list_services", side_effect=AnsibleEcsError(message="boom")):
        with pytest.raises(AnsibleFailJson):
            ecs_service_info.main()
    module.fail_json_aws_error.assert_called_once()
