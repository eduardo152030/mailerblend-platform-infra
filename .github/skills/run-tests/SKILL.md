---
name: run-tests
description: Run scoped visible Python, shell, Terraform, or package tests before completion, after implementation changes, or when diagnosing a failing test without looping.
---
# Run visible tests

Use the narrowest command that covers the changed behavior. Never claim an unrun test passed.

1. Check `PLAN.md` for the required commands and select tests for the changed paths. Use synthetic fixtures and local/unit contracts first.
2. Common verified commands from repository root:

```bash
python3 -m unittest discover -s terraform/proxmox/tests/mac_ai -v
python3 -m unittest discover -s terraform/proxmox/tests/knowledge-platform -v
python3 -m unittest discover -s terraform/proxmox/tests/agent_notifications -v
python3 -m unittest discover -s terraform/proxmox/tests/crm -p 'test_lss_wave2_qa.py' -v
python3 -m unittest discover -s terraform/proxmox/tests/crm -p 'test_lss_inference_transport.py' -v
python3 -m unittest discover -s terraform/proxmox/tests/crm -p 'test_lss_on_demand.py' -v
terraform -chdir=terraform/proxmox fmt -check -recursive
git diff --check
```

3. For a specific module, prefer `python3 -m unittest path.to.test_module -v` from the appropriate project directory. Compile changed Python with `python3 -m py_compile <files>` and check changed shell with `bash -n <files>`.
4. Do not run `make apply`, `make deploy-all`, `terraform apply`, `terraform destroy`, or production lifecycle commands as tests. CT637 or other real-component acceptance requires its own explicit scope and isolated synthetic resources.
5. Run a suite once; its final output is authoritative. On failure, read the first relevant traceback, change a concrete cause, then rerun only the affected test before the broader suite. Do not repeat an unchanged command hoping for a different result.
6. Never weaken tests, delete assertions, edit hidden tests, or change requirement/README text to obtain a pass. Report implementation/spec gaps instead.
7. Before done, record in `STATE.md` and the result: exact command, exit status, tests run/failed/skipped, and remaining unrun coverage. Distinguish unit/static PASS from QA, deployment, and production acceptance.
