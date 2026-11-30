#!/usr/bin/env bash
set -euo pipefail
stack=SistenovoQaHttps
region=eu-west-1
action=${1:?review or apply}
name=${2:?unique change-set name}
[[ $name =~ ^qa-[a-zA-Z0-9-]+$ ]]
aws=(aws --region "$region" cloudformation)
if [[ $action == review ]]; then
  "${aws[@]}" validate-template --template-body "file://${3:?versioned template}" >/dev/null
  "${aws[@]}" create-change-set --stack-name "$stack" --change-set-name "$name" --change-set-type CREATE \
    --template-body "file://$3" --parameters "file://${4:?restricted parameter JSON}" >/dev/null
  "${aws[@]}" wait change-set-create-complete --stack-name "$stack" --change-set-name "$name"
elif [[ $action != apply ]]; then
  exit 2
fi
plan=$("${aws[@]}" describe-change-set --stack-name "$stack" --change-set-name "$name")
printf '%s' "$plan" | python3 -c '
import json, sys
p = json.load(sys.stdin)
expected = {
 "RelayFirewall": "AWS::EC2::SecurityGroup", "Relay": "AWS::EC2::Instance",
 "Address": "AWS::EC2::EIP", "AddressAssociation": "AWS::EC2::EIPAssociation",
 "CrmDns": "AWS::Route53::RecordSet", "WebDns": "AWS::Route53::RecordSet",
 "QaCredentials": "AWS::SecretsManager::Secret",
}
assert p["Status"] == "CREATE_COMPLETE" and p["ExecutionStatus"] == "AVAILABLE"
assert p["StackName"] == "SistenovoQaHttps"
resources = [c["ResourceChange"] for c in p["Changes"]]
assert {r["LogicalResourceId"]: r["ResourceType"] for r in resources} == expected
assert all(r["Action"] == "Add" for r in resources)
print(p["ChangeSetId"])
for r in resources:
 print(r["Action"], r["LogicalResourceId"], r["ResourceType"])
'
if [[ $action == apply ]]; then
  actual=$(printf '%s' "$plan" | python3 -c 'import json,sys; print(json.load(sys.stdin)["ChangeSetId"])')
  test "$actual" = "${3:?reviewed change-set ARN}"
  "${aws[@]}" execute-change-set --stack-name "$stack" --change-set-name "$actual"
  "${aws[@]}" wait stack-create-complete --stack-name "$stack"
fi
