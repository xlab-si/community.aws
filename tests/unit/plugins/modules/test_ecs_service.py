# Copyright: Contributors to the Ansible project
# GNU General Public License v3.0+ (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from unittest.mock import MagicMock
from unittest.mock import patch

import botocore
import pytest

from ansible_collections.community.aws.plugins.module_utils.ecs import AnsibleEcsError
from ansible_collections.community.aws.plugins.modules import ecs_service

module_name = "ansible_collections.community.aws.plugins.modules.ecs_service"

NAME = "my-service"
CLUSTER = "my-cluster"
TASK_DEFINITION = "my-task:1"
TASK_DEFINITION_ARN = "arn:aws:ecs:eu-west-1:123456789012:task-definition/my-task:1"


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


def _params(**overrides):
    params = dict(
        state="present",
        name=NAME,
        cluster=CLUSTER,
        task_definition=TASK_DEFINITION,
        load_balancers=[],
        desired_count=1,
        client_token="",
        role="",
        delay=10,
        repeat=10,
        force_new_deployment=False,
        force_deletion=False,
        deployment_controller={},
        deployment_configuration={},
        wait=False,
        placement_constraints=[],
        purge_placement_constraints=False,
        placement_strategy=[],
        purge_placement_strategy=False,
        health_check_grace_period_seconds=None,
        network_configuration=None,
        launch_type=None,
        platform_version=None,
        service_registries=[],
        scheduling_strategy=None,
        capacity_provider_strategy=[],
        propagate_tags=None,
        tags=None,
        enable_execute_command=None,
    )
    params.update(overrides)
    return params


@pytest.fixture(name="module")
def fixture_module():
    module = MagicMock()
    module.check_mode = False
    module.params = _params()
    module.exit_json.side_effect = _raise(AnsibleExitJson)
    module.fail_json.side_effect = _raise(AnsibleFailJson)
    return module


def _service(**overrides):
    service = dict(
        serviceName=NAME,
        status="ACTIVE",
        taskDefinition=TASK_DEFINITION_ARN,
        desiredCount=1,
        schedulingStrategy="REPLICA",
        loadBalancers=[],
        tags={},
        deployments=[{"id": "d"}],
        events=[{"id": "e"}],
    )
    service.update(overrides)
    return service


def _run(func, *args):
    with pytest.raises(AnsibleExitJson) as exc:
        func(*args)
    return exc.value.kwargs


# Diff logic


def test_service_matches_identical(module):
    assert ecs_service._service_matches(module, _service(), []) is True


@pytest.mark.parametrize(
    "param,value,service",
    [
        ("task_definition", "my-task:2", {}),
        ("health_check_grace_period_seconds", 30, {"healthCheckGracePeriodSeconds": 10}),
        ("propagate_tags", "SERVICE", {}),
        ("tags", {"a": "b"}, {}),
        ("enable_execute_command", True, {}),
        ("desired_count", 3, {}),
    ],
)
def test_service_matches_difference(module, param, value, service):
    module.params[param] = value
    assert ecs_service._service_matches(module, _service(**service), []) is False


def test_service_matches_load_balancers(module):
    load_balancers = [dict(targetGroupArn="arn", containerName="c", containerPort=80)]
    assert ecs_service._service_matches(module, _service(), load_balancers) is False
    assert ecs_service._service_matches(module, _service(loadBalancers=load_balancers), load_balancers) is True


def test_service_matches_code_deploy_ignores_task_definition(module):
    module.params["task_definition"] = "my-task:2"
    service = _service(deploymentController={"type": "CODE_DEPLOY"})
    assert ecs_service._service_matches(module, service, []) is True


@pytest.mark.parametrize(
    "param,requested,current,matches",
    [
        ("placement_constraints", [dict(type="distinctInstance", expression=None)], [], False),
        (
            "placement_constraints",
            [dict(type="distinctInstance", expression=None)],
            [dict(type="distinctInstance")],
            True,
        ),
        (
            "placement_constraints",
            [dict(type="memberOf", expression="attribute:a == b")],
            [dict(type="memberOf", expression="attribute:a == c")],
            False,
        ),
        (
            "placement_constraints",
            [dict(type="distinctInstance", expression=None), dict(type="memberOf", expression="x")],
            [dict(type="memberOf", expression="x"), dict(type="distinctInstance")],
            True,
        ),
        ("placement_strategy", [dict(type="spread", field="host")], [], False),
        ("placement_strategy", [dict(type="binpack", field="memory")], [dict(type="binpack", field="MEMORY")], True),
        (
            "placement_strategy",
            [dict(type="spread", field="host"), dict(type="binpack", field="memory")],
            [dict(type="binpack", field="MEMORY"), dict(type="spread", field="host")],
            False,
        ),
    ],
)
def test_service_matches_placement(module, param, requested, current, matches):
    module.params[param] = requested
    key = "placementConstraints" if param == "placement_constraints" else "placementStrategy"
    assert ecs_service._service_matches(module, _service(**{key: current}), []) is matches


@pytest.mark.parametrize(
    "param,purge,key",
    [
        ("placement_constraints", "purge_placement_constraints", "placementConstraints"),
        ("placement_strategy", "purge_placement_strategy", "placementStrategy"),
    ],
)
def test_service_matches_placement_purge(module, param, purge, key):
    service = _service(**{key: [dict(type="random")]})
    # Nothing requested keeps the existing rules, unless purging.
    assert ecs_service._service_matches(module, service, []) is True
    module.params[purge] = True
    assert ecs_service._service_matches(module, service, []) is False
    assert ecs_service._service_matches(module, _service(), []) is True


def test_service_matches_daemon_ignores_desired_count(module):
    module.params.update(scheduling_strategy="DAEMON", desired_count=None)
    assert ecs_service._service_matches(module, _service(desiredCount=5), []) is True


def test_load_balancers_container_port_is_int(module):
    module.params["load_balancers"] = [
        dict(targetGroupArn="arn", containerPort="80"),
        dict(targetGroupArn="arn2"),
    ]
    assert ecs_service._load_balancers(module) == [
        dict(targetGroupArn="arn", containerPort=80),
        dict(targetGroupArn="arn2"),
    ]


# Request parameters


def test_network_configuration_none(module):
    assert ecs_service._network_configuration(module) is None


def test_network_configuration_without_subnets_fails(module):
    module.params["network_configuration"] = dict(subnets=None, security_groups=None, assign_public_ip=None)
    with pytest.raises(AnsibleFailJson) as exc:
        ecs_service._network_configuration(module)
    assert exc.value.kwargs["msg"] == "Network configuration must include subnets"


@pytest.mark.parametrize("public_ip,expected", [(True, "ENABLED"), (False, "DISABLED")])
def test_network_configuration_ids(module, public_ip, expected):
    module.params["network_configuration"] = dict(
        subnets=["subnet-1"], security_groups=["sg-1"], assign_public_ip=public_ip
    )
    assert ecs_service._network_configuration(module) == dict(
        awsvpcConfiguration=dict(subnets=["subnet-1"], securityGroups=["sg-1"], assignPublicIp=expected)
    )
    module.client.assert_not_called()


def test_network_configuration_resolves_group_names(module):
    module.params["network_configuration"] = dict(subnets=["subnet-1"], security_groups=["web"], assign_public_ip=None)
    with patch(f"{module_name}.get_security_group_ids", return_value=["sg-1"]) as lookup:
        config = ecs_service._network_configuration(module)

    assert config == dict(awsvpcConfiguration=dict(subnets=["subnet-1"], securityGroups=["sg-1"]))
    lookup.assert_called_once_with(module.client.return_value, "subnet-1", ["web"])
    module.client.assert_called_once_with("ec2")


def test_create_params_minimal(module):
    assert ecs_service._create_params(module, []) == dict(
        cluster=CLUSTER, taskDefinition=TASK_DEFINITION, desiredCount=1
    )


def test_create_params_full(module):
    module.params.update(
        client_token="token",
        role="role",
        launch_type="EC2",
        platform_version="1.4.0",
        propagate_tags="SERVICE",
        scheduling_strategy="REPLICA",
        health_check_grace_period_seconds=30,
        tags={"a": "b"},
        enable_execute_command=True,
        placement_constraints=[dict(type="distinctInstance", expression=None)],
        placement_strategy=[dict(type="spread", field="host")],
        capacity_provider_strategy=[dict(capacity_provider="FARGATE", weight=1, base=None)],
        deployment_configuration=dict(maximum_percent=200, minimum_healthy_percent=100),
        deployment_controller=dict(type="ECS"),
        service_registries=[dict(container_name="c", container_port=80)],
    )
    load_balancers = [dict(targetGroupArn="arn", containerName="c", containerPort=80)]

    request = ecs_service._create_params(module, load_balancers)

    assert request["clientToken"] == "token"
    assert request["role"] == "role"
    assert request["launchType"] == "EC2"
    assert request["healthCheckGracePeriodSeconds"] == 30
    assert request["tags"] == [dict(key="a", value="b")]
    assert request["enableExecuteCommand"] is True
    assert request["placementConstraints"] == [dict(type="distinctInstance")]
    assert request["placementStrategy"] == [dict(type="spread", field="host")]
    assert request["capacityProviderStrategy"] == [dict(capacityProvider="FARGATE", weight=1)]
    assert request["deploymentConfiguration"] == dict(maximumPercent=200, minimumHealthyPercent=100)
    assert request["deploymentController"] == dict(type="ECS")
    assert request["serviceRegistries"] == [dict(containerName="c", containerPort=80)]
    assert request["loadBalancers"] == load_balancers


def test_create_params_grace_period_needs_load_balancer(module):
    module.params["health_check_grace_period_seconds"] = 30
    assert "healthCheckGracePeriodSeconds" not in ecs_service._create_params(module, [])


def test_update_params_minimal(module):
    assert ecs_service._update_params(module, _service(), [], "ECS") == dict(
        cluster=CLUSTER, taskDefinition=TASK_DEFINITION, desiredCount=1
    )


def test_update_params_force_new_deployment_reuses_task_definition(module):
    module.params.update(task_definition=None, force_new_deployment=True)
    request = ecs_service._update_params(module, _service(), [], "ECS")
    assert request["taskDefinition"] == TASK_DEFINITION_ARN
    assert request["forceNewDeployment"] is True


def test_update_params_code_deploy_skips_task_definition_and_load_balancers(module):
    module.params["network_configuration"] = dict(subnets=["subnet-1"], security_groups=None, assign_public_ip=None)
    load_balancers = [dict(targetGroupArn="arn")]
    request = ecs_service._update_params(module, _service(), load_balancers, "CODE_DEPLOY")
    assert "taskDefinition" not in request
    assert "networkConfiguration" not in request
    assert "loadBalancers" not in request


def test_update_params_options(module):
    module.params.update(
        network_configuration=dict(subnets=["subnet-1"], security_groups=None, assign_public_ip=None),
        deployment_configuration=dict(maximum_percent=200),
        placement_constraints=[dict(type="distinctInstance", expression=None)],
        placement_strategy=[dict(type="spread", field="host")],
        capacity_provider_strategy=[dict(capacity_provider="FARGATE", weight=1, base=0)],
        health_check_grace_period_seconds=0,
        enable_execute_command=False,
    )
    load_balancers = [dict(targetGroupArn="arn")]

    request = ecs_service._update_params(module, _service(), load_balancers, "ECS")

    assert request["networkConfiguration"] == dict(awsvpcConfiguration=dict(subnets=["subnet-1"]))
    assert request["deploymentConfiguration"] == dict(maximumPercent=200)
    assert request["placementConstraints"] == [dict(type="distinctInstance")]
    assert request["placementStrategy"] == [dict(type="spread", field="host")]
    assert request["capacityProviderStrategy"] == [dict(capacityProvider="FARGATE", weight=1, base=0)]
    assert request["healthCheckGracePeriodSeconds"] == 0
    assert request["enableExecuteCommand"] is False
    assert request["loadBalancers"] == load_balancers


def test_update_params_purge(module):
    module.params.update(purge_placement_constraints=True, purge_placement_strategy=True)
    request = ecs_service._update_params(module, _service(), [], "ECS")
    assert request["placementConstraints"] == []
    assert request["placementStrategy"] == []


# Update restrictions


@pytest.mark.parametrize(
    "params,service,message",
    [
        (dict(scheduling_strategy="DAEMON"), {}, "scheduling strategy"),
        (dict(service_registries=[dict(arn="a")]), {}, "service registries"),
        (dict(capacity_provider_strategy=[dict(capacity_provider="FARGATE")]), {"launchType": "EC2"}, "launch_type to"),
        (dict(launch_type="EC2"), {"capacityProviderStrategy": []}, "capacity_provider_strategy to launch_type"),
        (dict(), {"deploymentController": {"type": "EXTERNAL"}, "loadBalancers": [{"a": 1}]}, "load balancers"),
        (dict(propagate_tags="SERVICE"), {}, "propagation tags"),
        (dict(tags={"a": "b"}), {"tags": {"a": "c"}}, "change tags"),
    ],
)
def test_check_update_allowed_fails(module, params, service, message):
    module.params.update(params)
    with pytest.raises(AnsibleFailJson) as exc:
        ecs_service._check_update_allowed(module, _service(**service), [], ecs_service._service_registries(module))
    assert message in exc.value.kwargs["msg"]
    assert exc.value.kwargs["changed"] is False


def test_check_update_allowed_ok(module):
    ecs_service._check_update_allowed(module, _service(), [], [])
    module.fail_json.assert_not_called()


# Status check


def test_status_check_missing_service_and_deleting_state(module):
    ecs_service._ecs_service_status_check(MagicMock(), module, None)
    module.params["state"] = "deleting"
    ecs_service._ecs_service_status_check(MagicMock(), module, _service(status="DRAINING"))
    module.exit_json.assert_not_called()


def test_status_check_present_draining_fails(module):
    with pytest.raises(AnsibleFailJson) as exc:
        ecs_service._ecs_service_status_check(MagicMock(), module, _service(status="DRAINING"))
    assert "DRAINING" in exc.value.kwargs["msg"]


def test_status_check_present_active_continues(module):
    ecs_service._ecs_service_status_check(MagicMock(), module, _service())
    module.exit_json.assert_not_called()


@pytest.mark.parametrize("status", ["INACTIVE", "DRAINING"])
def test_status_check_absent_noop(module, status):
    module.params["state"] = "absent"
    with patch(f"{module_name}.wait_for_service") as wait:
        result = _run(ecs_service._ecs_service_status_check, MagicMock(), module, _service(status=status))

    assert result["changed"] is False
    assert f"already {status}" in result["msg"]
    assert "deployments" not in result["ansible_facts"]
    wait.assert_not_called()


def test_status_check_absent_draining_waits(module):
    module.params.update(state="absent", wait=True)
    client = MagicMock()
    with patch(f"{module_name}.wait_for_service") as wait:
        _run(ecs_service._ecs_service_status_check, client, module, _service(status="DRAINING"))
    wait.assert_called_once_with(client, CLUSTER, NAME, "inactive", 10, 10)


def test_status_check_absent_draining_check_mode_does_not_wait(module):
    module.params.update(state="absent", wait=True)
    module.check_mode = True
    with patch(f"{module_name}.wait_for_service") as wait:
        _run(ecs_service._ecs_service_status_check, MagicMock(), module, _service(status="DRAINING"))
    wait.assert_not_called()


def test_status_check_absent_active_continues(module):
    module.params["state"] = "absent"
    ecs_service._ecs_service_status_check(MagicMock(), module, _service())
    module.exit_json.assert_not_called()


# state=present


def test_present_create(module):
    client = MagicMock()
    created = _service(tags={"a": "b"})
    with patch(f"{module_name}.create_service", return_value={"serviceName": NAME}) as create:
        with patch(f"{module_name}.get_service", return_value=created):
            result = _run(ecs_service.ensure_present, client, module, None)

    assert result["changed"] is True
    assert result["service"] == created
    assert result["msg"] == f"Created service {NAME}."
    create.assert_called_once_with(client, NAME, dict(cluster=CLUSTER, taskDefinition=TASK_DEFINITION, desiredCount=1))


def test_present_create_falls_back_to_response(module):
    with patch(f"{module_name}.create_service", return_value={"serviceName": NAME}):
        with patch(f"{module_name}.get_service", return_value=None):
            result = _run(ecs_service.ensure_present, MagicMock(), module, None)
    assert result["service"] == {"serviceName": NAME}


def test_present_create_check_mode(module):
    module.check_mode = True
    module.params["tags"] = {"a": "b"}
    with patch(f"{module_name}.create_service") as create:
        result = _run(ecs_service.ensure_present, MagicMock(), module, None)

    create.assert_not_called()
    assert result["changed"] is True
    assert result["msg"].startswith("Check mode: would have created")
    assert result["service"] == dict(serviceName=NAME, taskDefinition=TASK_DEFINITION, desiredCount=1, tags={"a": "b"})


def test_present_create_check_mode_minimal(module):
    module.check_mode = True
    module.params.update(task_definition=None, desired_count=None, force_new_deployment=True)
    result = _run(ecs_service.ensure_present, MagicMock(), module, None)
    assert result["service"] == dict(serviceName=NAME, tags={})


def test_present_recreates_inactive_service(module):
    with patch(f"{module_name}.create_service", return_value={}) as create:
        with patch(f"{module_name}.get_service", return_value=_service()):
            result = _run(ecs_service.ensure_present, MagicMock(), module, _service(status="INACTIVE"))
    create.assert_called_once()
    assert result["changed"] is True


def test_present_no_change(module):
    service = _service()
    with patch(f"{module_name}.update_service") as update:
        result = _run(ecs_service.ensure_present, MagicMock(), module, service)

    update.assert_not_called()
    assert result == dict(changed=False, msg=f"No changes needed for service {NAME}.", service=service)


def test_present_update(module):
    module.params["desired_count"] = 3
    client = MagicMock()
    updated = _service(desiredCount=3)
    with patch(f"{module_name}.update_service", return_value={}) as update:
        with patch(f"{module_name}.get_service", return_value=updated):
            result = _run(ecs_service.ensure_present, client, module, _service())

    update.assert_called_once_with(client, NAME, dict(cluster=CLUSTER, taskDefinition=TASK_DEFINITION, desiredCount=3))
    assert result["changed"] is True
    assert result["service"] == updated
    assert result["msg"] == f"Updated service {NAME}."


def test_present_update_falls_back_to_response(module):
    module.params["desired_count"] = 3
    with patch(f"{module_name}.update_service", return_value={"serviceName": NAME}):
        with patch(f"{module_name}.get_service", return_value=None):
            result = _run(ecs_service.ensure_present, MagicMock(), module, _service())
    assert result["service"] == {"serviceName": NAME}


def test_present_force_new_deployment_updates_matching_service(module):
    module.params["force_new_deployment"] = True
    with patch(f"{module_name}.update_service", return_value={}) as update:
        with patch(f"{module_name}.get_service", return_value=_service()):
            result = _run(ecs_service.ensure_present, MagicMock(), module, _service())
    assert update.call_args[0][2]["forceNewDeployment"] is True
    assert result["changed"] is True


def test_present_update_check_mode(module):
    module.check_mode = True
    module.params["desired_count"] = 3
    service = _service()
    with patch(f"{module_name}.update_service") as update:
        result = _run(ecs_service.ensure_present, MagicMock(), module, service)

    update.assert_not_called()
    assert result["changed"] is True
    assert result["msg"].startswith("Check mode: would have updated")
    assert result["service"] == service


def test_present_update_not_allowed_fails_also_in_check_mode(module):
    module.check_mode = True
    module.params.update(task_definition="my-task:2", scheduling_strategy="DAEMON")
    with pytest.raises(AnsibleFailJson) as exc:
        ecs_service.ensure_present(MagicMock(), module, _service())
    assert "scheduling strategy" in exc.value.kwargs["msg"]


# state=absent


def test_absent_missing(module):
    module.params["state"] = "absent"
    result = _run(ecs_service.ensure_absent, MagicMock(), module, None)
    assert result == dict(changed=False, msg=f"Service {NAME} does not exist.", service={})


def test_absent_delete(module):
    module.params.update(state="absent", force_deletion=True)
    client = MagicMock()
    service = _service()
    with patch(f"{module_name}.delete_service") as delete:
        with patch(f"{module_name}.wait_for_service") as wait:
            result = _run(ecs_service.ensure_absent, client, module, service)

    delete.assert_called_once_with(client, CLUSTER, NAME, True)
    wait.assert_not_called()
    assert result["changed"] is True
    assert result["msg"] == f"Deleted service {NAME}."
    assert "deployments" not in result["ansible_facts"]
    assert result["service"] == service


def test_absent_delete_and_wait(module):
    module.params.update(state="absent", wait=True)
    client = MagicMock()
    with patch(f"{module_name}.delete_service"):
        with patch(f"{module_name}.wait_for_service") as wait:
            _run(ecs_service.ensure_absent, client, module, _service())
    wait.assert_called_once_with(client, CLUSTER, NAME, "inactive", 10, 10)


def test_absent_check_mode(module):
    module.params["state"] = "absent"
    module.check_mode = True
    with patch(f"{module_name}.delete_service") as delete:
        result = _run(ecs_service.ensure_absent, MagicMock(), module, _service())

    delete.assert_not_called()
    assert result["changed"] is True
    assert result["msg"] == f"Check mode: would have deleted service {NAME}."


# state=deleting


def test_deleting_missing_service_fails(module):
    module.params["state"] = "deleting"
    with pytest.raises(AnsibleFailJson) as exc:
        ecs_service.wait_for_service_deletion(MagicMock(), module, None)
    assert exc.value.kwargs["msg"] == f"Service {NAME} not found."


def test_deleting_inactive_service(module):
    module.params["state"] = "deleting"
    with patch(f"{module_name}.wait_for_service") as wait:
        result = _run(ecs_service.wait_for_service_deletion, MagicMock(), module, _service(status="INACTIVE"))
    wait.assert_not_called()
    assert result["changed"] is False


def test_deleting_waits_for_inactive(module):
    module.params["state"] = "deleting"
    client = MagicMock()
    inactive = _service(status="INACTIVE")
    with patch(f"{module_name}.wait_for_service") as wait:
        with patch(f"{module_name}.get_service", return_value=inactive):
            result = _run(ecs_service.wait_for_service_deletion, client, module, _service(status="DRAINING"))

    wait.assert_called_once_with(client, CLUSTER, NAME, "inactive", 10, 10)
    assert result["changed"] is True
    assert result["service"] == inactive


def test_deleting_waits_service_vanished(module):
    module.params["state"] = "deleting"
    draining = _service(status="DRAINING")
    with patch(f"{module_name}.wait_for_service"):
        with patch(f"{module_name}.get_service", return_value=None):
            result = _run(ecs_service.wait_for_service_deletion, MagicMock(), module, draining)
    assert result["service"] == draining


# main


@pytest.fixture(name="main_module")
def fixture_main_module(module):
    with patch(f"{module_name}.AnsibleAWSModule", return_value=module):
        yield module


def _main(module):
    with pytest.raises(AnsibleExitJson) as exc:
        ecs_service.main()
    return exc.value.kwargs, module


@pytest.mark.parametrize(
    "params,message",
    [
        (dict(scheduling_strategy="REPLICA", desired_count=None), "missing desired_count"),
        (dict(task_definition=None), "Either task_definition or force_new_deployment"),
        (dict(capacity_provider_strategy=[{}] * 7), "maximum of six capacity providers"),
    ],
)
def test_main_validation_errors(main_module, params, message):
    main_module.params.update(params)
    with patch(f"{module_name}.get_service") as get:
        with pytest.raises(AnsibleFailJson) as exc:
            ecs_service.main()

    assert message in exc.value.kwargs["msg"]
    assert exc.value.kwargs["service"] == {}
    get.assert_not_called()


@pytest.mark.parametrize(
    "state,target",
    [("present", "ensure_present"), ("absent", "ensure_absent"), ("deleting", "wait_for_service_deletion")],
)
def test_main_dispatch(main_module, state, target):
    main_module.params["state"] = state
    service = _service()
    with patch(f"{module_name}.get_service", return_value=service):
        with patch(f"{module_name}.{target}", side_effect=_raise(AnsibleExitJson)) as handler:
            with pytest.raises(AnsibleExitJson):
                ecs_service.main()
    handler.assert_called_once_with(main_module.client.return_value, main_module, service)


def test_main_boto_error(main_module):
    error = botocore.exceptions.ClientError({"Error": {"Code": "X", "Message": "x"}}, "op")
    main_module.client.side_effect = error
    main_module.fail_json_aws.side_effect = _raise(AnsibleFailJson)
    with pytest.raises(AnsibleFailJson) as exc:
        ecs_service.main()
    assert exc.value.kwargs["msg"] == "Failed to connect to AWS."


def test_main_ecs_error(main_module):
    main_module.fail_json_aws_error.side_effect = _raise(AnsibleFailJson)
    with patch(f"{module_name}.get_service", side_effect=AnsibleEcsError(message="boom")):
        with pytest.raises(AnsibleFailJson):
            ecs_service.main()
    main_module.fail_json_aws_error.assert_called_once()
