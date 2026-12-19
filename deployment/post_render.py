#!/usr/bin/env python3
"""Helm post-renderer: SQLite/PVC usa apenas um pod; upgrades precisam recriar o pod."""

import sys

import yaml

resources = list(yaml.safe_load_all(sys.stdin))
for resource in resources:
    if (
        resource
        and resource.get("kind") == "Deployment"
        and resource["metadata"]["name"].endswith("api-server")
    ):
        resource["spec"]["strategy"] = {"type": "Recreate"}
yaml.safe_dump_all(resources, sys.stdout, sort_keys=False)
