# CloudOps Agent Skills

用自然語言或 Python CLI 查詢 EC2、Cloud Run 和 Cloudflare DNS。各平台可以單獨使用。程式只提供三個唯讀查詢，使用官方 SDK，不需要 MCP。

## 快速開始（WSL / Bash，Python 3.12）

在專案根目錄執行。若已有 .env，保留原檔。

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest -v
cp -n .env.example .env
chmod 600 .env
```

測試使用模擬回應，不需要雲端帳號。若使用 SOCKS proxy，另安裝 `python -m pip install 'httpx[socks]'`。

只需在本機 .env 取消所選平台設定的註解並填入實際值。CLI 讀取程序環境，請只載入你自己檢查過的 shell 檔。不要將金鑰貼入對話或提交至 Git。

```bash
set -a
source .env
set +a
```

| 查詢 | 設定與權限 | 指令 |
| --- | --- | --- |
| EC2 | AWS_PROFILE 或 AWS_ACCESS_KEY_ID、AWS_SECRET_ACCESS_KEY，暫時憑證加 AWS_SESSION_TOKEN。需 ec2:DescribeInstances | `python cloudops.py ec2 --region ap-northeast-1` |
| Cloud Run | GOOGLE_CLOUD_PROJECT，啟用 Cloud Run API，需 run.services.list。使用 gcloud auth application-default login 或以 GOOGLE_APPLICATION_CREDENTIALS 指向專案外的 ADC 設定檔 | `python cloudops.py cloud-run --region asia-east1` |
| DNS | CLOUDFLARE_ZONE_ID 與 CLOUDFLARE_API_TOKEN，限指定 Zone 的 DNS Read | `python cloudops.py dns` |

可替換區域。成功輸出 JSON（service、scope、count、items），零筆也算成功。退出碼 1 代表設定或查詢失敗，2 代表指令格式錯誤。請先確認所在帳號及專案，避免公開含有內部資源的輸出。

## Agent 使用方式

在有權讀取此專案的 Agent 中指定 AGENTS.md 與對應的 skills 子目錄。例如「依 skills/cloudflare-dns/SKILL.md 列出目前 Zone 的 A 和 CNAME」。請從已設定環境變數的終端啟動 Agent。自動探索方式依用戶端而異。

## MCP 評估

以下是可選的後續整合，尚未接入或實測。MCP 用戶端的登入與工具授權需另行設定。

| 平台 | 查詢方式與限制 |
| --- | --- |
| [AWS MCP](https://docs.aws.amazon.com/signin/latest/userguide/aws-mcp-server.html) | 依用戶端使用 SigV4 或 OAuth。需確認可用工具允許 DescribeInstances，並限制 IAM 權限。 |
| [Cloud Run MCP](https://docs.cloud.google.com/run/docs/reference/mcp/tools_list/list_services) | 有 list_services 工具。需設定相容的 Google OAuth 或 ADC 驗證及 IAM 權限。 |
| [Cloudflare MCP](https://developers.cloudflare.com/agents/model-context-protocol/cloudflare/servers-for-cloudflare/) | API MCP 可評估透過 OAuth 或受限 Token 查詢 DNS records。通用 API 工具也能提出寫入要求，必須限制 Token 範圍。 |

DNS 寫入、部署、成本分析不在目前版本內。
