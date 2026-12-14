import io
import json
import os
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch

import httpx
from cloudflare import Cloudflare
from google.cloud import run_v2
from google.api_core.exceptions import PermissionDenied, Unauthenticated

import cloudops


class Inventory(unittest.TestCase):
    def invoke(self, *args, status=0):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            self.assertEqual(cloudops.main(args), status)
        self.assertNotIn("secret-token", out.getvalue() + err.getvalue())
        return err.getvalue() if status else json.loads(out.getvalue())

    @patch("boto3.client")
    def test_ec2_pages(self, client):
        instance = dict(InstanceId="i-test", InstanceType="t3.micro", State=dict(Name="running"))
        paginator = client.return_value.get_paginator
        paginator.return_value.paginate.return_value = [
            {"Reservations": []}, {"Reservations": [{"Instances": [instance]}]}]
        data = self.invoke("ec2", "--region", "ap-northeast-1")
        paginator.assert_called_once_with("describe_instances")
        self.assertEqual(data["items"][0]["state"], "running")

    @patch.dict(os.environ, {"GOOGLE_CLOUD_PROJECT": "demo-project"}, clear=True)
    @patch("google.cloud.run_v2.ServicesClient", autospec=True)
    def test_run(self, client):
        listing = client.return_value.list_services
        listing.return_value = [run_v2.Service(name="services/demo", uri="https://example.org")]
        args = ("cloud-run", "--region", "asia-east1")
        self.assertEqual(self.invoke(*args)["items"][0]["name"], "demo")
        listing.assert_called_once_with(parent="projects/demo-project/locations/asia-east1")
        listing.return_value = []
        self.assertEqual(self.invoke(*args)["count"], 0)
        for exc, message in [(PermissionDenied, "存取遭拒"), (Unauthenticated, "驗證失敗")]:
            listing.side_effect = exc("secret-token")
            self.assertIn(message, self.invoke(*args, status=1))

    @patch.dict(os.environ, {}, clear=True)
    def test_missing(self):
        self.assertIn("CLOUDFLARE_ZONE_ID", self.invoke("dns", status=1))

    @patch.dict(os.environ, {"CLOUDFLARE_API_TOKEN": "secret-token",
                             "CLOUDFLARE_ZONE_ID": "a"*32}, clear=True)
    def test_dns(self):
        def handler(request):
            self.assertEqual(request.method, "GET")
            kind = request.url.params["type"]
            if "page" in request.url.params:
                return httpx.Response(200, json=dict(success=True, result=[]))
            row = dict(type=kind, name="example.org", proxied=True,
                       content="192.0.2.1" if kind == "A" else "test.example.org")
            return httpx.Response(200, json=dict(success=True, result=[row],
                                  result_info=dict(page=1, total_pages=1, total_count=1)))
        http = httpx.Client(transport=httpx.MockTransport(handler))
        with patch("cloudflare.Cloudflare", return_value=Cloudflare(api_token="secret-token", http_client=http)):
            self.assertEqual([i["type"] for i in self.invoke("dns")["items"]], ["A", "CNAME"])

    @patch("cloudflare.Cloudflare")
    def test_reject_delete(self, client):
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            cloudops.main(["dns", "delete"])
        client.assert_not_called()
