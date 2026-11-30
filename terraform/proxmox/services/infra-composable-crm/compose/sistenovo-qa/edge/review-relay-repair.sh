#!/usr/bin/env bash
# Repair only the QA relay bootstrap, keeping DNS, EIP and secrets.
set -euo pipefail
stack=SistenovoQaHttps
name=qa-relay-bootstrap
aws=(aws --region eu-west-1 cloudformation)
if [[ ${1:?review or apply} == review ]]; then
  "${aws[@]}" create-change-set --stack-name "$stack" --change-set-name "$name" --change-set-type UPDATE \
    --template-body "file://${2:?versioned template}" --parameters "file://${3:?QA parameter JSON}" >/dev/null
  "${aws[@]}" wait change-set-create-complete --stack-name "$stack" --change-set-name "$name"
elif [[ $1 != apply ]]; then exit 2; fi
plan=$("${aws[@]}" describe-change-set --stack-name "$stack" --change-set-name "$name")
printf '%s' "$plan" | python3 -c '
import json,sys
p=json.load(sys.stdin)
assert p["StackName"]=="SistenovoQaHttps"
assert p["Status"]=="CREATE_COMPLETE" and p["ExecutionStatus"]=="AVAILABLE"
rows=[i["ResourceChange"] for i in p["Changes"]]
assert {(r["Action"],r["LogicalResourceId"]) for r in rows} == {
 ("Remove","Relay"), ("Add","RelayBootstrapped"), ("Modify","AddressAssociation")
}
print(p["ChangeSetId"])
for r in rows: print(r["Action"],r["LogicalResourceId"],r["ResourceType"],r.get("Replacement",""))
'
if [[ $1 == apply ]]; then
  actual=$(printf '%s' "$plan" | python3 -c 'import json,sys; print(json.load(sys.stdin)["ChangeSetId"])')
  test "$actual" = "${2:?reviewed ARN}"
  "${aws[@]}" execute-change-set --stack-name "$stack" --change-set-name "$actual"
  "${aws[@]}" wait stack-update-complete --stack-name "$stack"
fi
