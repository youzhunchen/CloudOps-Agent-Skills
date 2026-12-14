"""Read-only inventory. Import only the selected provider."""
import argparse
import json
import os
import re
import sys


class ConfigError(Exception):
    pass


def setting(key, pattern=None):
    value = os.getenv(key, "").strip()
    if not value or (pattern and not re.fullmatch(pattern, value)):
        raise ConfigError(f"缺少或格式錯誤的環境變數 {key}")
    return value


def ec2(region):
    import boto3
    client = boto3.client("ec2", region_name=region)
    pages = client.get_paginator("describe_instances").paginate()
    rows = [
        dict(id=i["InstanceId"], type=i["InstanceType"], state=i["State"]["Name"])
        for page in pages for group in page["Reservations"] for i in group["Instances"]
    ]
    return {"region": region}, rows


def cloud_run(region):
    project = setting("GOOGLE_CLOUD_PROJECT", r"[a-z0-9-]+")
    from google.cloud import run_v2
    parent = f"projects/{project}/locations/{region}"
    services = run_v2.ServicesClient().list_services(parent=parent)
    return {"project": project, "region": region}, [
        dict(name=s.name.split("/")[-1], url=s.uri or None) for s in services
    ]


def dns():
    zone = setting("CLOUDFLARE_ZONE_ID", r"[a-fA-F0-9]{32}")
    token = setting("CLOUDFLARE_API_TOKEN")
    from cloudflare import Cloudflare
    with Cloudflare(api_token=token) as client:
        rows = [
            dict(name=r.name, type=r.type, target=r.content, proxied=r.proxied)
            for kind in ("A", "CNAME")
            for r in client.dns.records.list(zone_id=zone, type=kind)
        ]
    return {"zone": zone}, rows


def failure(exc):
    # Never forward SDK exception text, headers or raw response bodies.
    response = getattr(exc, "response", None)
    code = response.get("Error", {}).get("Code") if isinstance(response, dict) else None
    status = getattr(exc, "status_code", None) or getattr(exc, "code", None)
    if isinstance(exc, ConfigError):
        return str(exc)
    if isinstance(exc, ImportError):
        return "請安裝所選平台的 SDK"
    if type(exc).__name__ in ("NoCredentialsError", "PartialCredentialsError",
                              "DefaultCredentialsError", "ProfileNotFound"):
        return "找不到憑證或設定檔"
    if status == 401 or code in ("AuthFailure", "ExpiredToken", "InvalidClientTokenId") or type(exc).__name__ in ("RefreshError", "Unauthenticated"):
        return "驗證失敗，請檢查憑證是否過期"
    if status == 403 or code in ("UnauthorizedOperation", "AccessDenied"):
        return "存取遭拒，請檢查權限與資源範圍"
    return "查詢失敗，請檢查網路、憑證與服務設定"


def main(argv=None):
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(required=True)
    for name, action in (("ec2", ec2), ("cloud-run", cloud_run), ("dns", dns)):
        command = commands.add_parser(name)
        if name != "dns":
            command.add_argument("--region", required=True)
        command.set_defaults(action=action, service=name)
    args = parser.parse_args(argv)
    try:
        if hasattr(args, "region"):
            if not re.fullmatch(r"[a-z][a-z0-9-]+-[a-z0-9]+", args.region):
                raise ConfigError("區域格式錯誤")
            scope, items = args.action(args.region)
        else:
            scope, items = args.action()
        print(json.dumps(dict(service=args.service, scope=scope, count=len(items),
                              items=items), indent=2))
        return 0
    except Exception as exc:
        print(failure(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
