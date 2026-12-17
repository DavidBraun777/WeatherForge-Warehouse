# WeatherForge access and cost controls

**The public atlas has no BigQuery connection.** Visitors filter a fixed export and download files already inside the HTML. A visitor cannot charge a query to this project through the atlas. Every embedded value is public, including report locations and descriptions. Do not embed confidential data. The optional [Shiny workbench](workbench/README.md) reads local Parquet files on the analyst's machine.

## What the repository enforces

| Boundary | Behavior | Check |
| --- | --- | --- |
| Browser | A [Content Security Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy) denies network connections, embedded frames, workers, external images and form submissions. Only the hashed application script can run. Inline styling supports the map and charts. | [security.py](security.py) verifies the script digest, policy, links and downloads. [smoke.py](smoke.py) exercises the browser and watches for unexpected requests. |
| Public files | Two aggregate Parquet tables and their manifest must match the embedded download bytes. Only an empty `.nojekyll` marker and the verified `index.html` belong in a release directory. | [Parquet verification](parquet_exports.py) checks column types and all rows. The stage check rejects changed bytes, directories, symlinks and extra files. |
| Validation | The [workflow](../.github/workflows/portfolio-validation.yml) has read-only repository access. Validation requires no Google credentials. | The [gate](gate.py) verifies saved data offline. It never invokes the authenticated export command. |
| Refresh | Only a maintainer runs [SQL 13](../sql/13_export_serving.sql). The [CLI](serving.py) submits a fixed read-only query with a 1,073,741,824-byte maximum in the US region. | [Importer tests](test_serving.py) check the cap and reject unreconciled output. Follow the [export procedure](SERVING.md). |

After installing the [validation dependencies](README.md), run these checks before pushing. The optional second command also verifies an existing release candidate.

```sh
python portfolio/security.py --check
python portfolio/security.py --check --stage /path/to/verified-site
```

The scanner checks the current portfolio tree for common cloud credential formats, local key files and tokens. It skips virtual environments and Python caches. It cannot detect every secret or inspect earlier commits. A passing check does not establish that a contributor, dependency or hosting account is trustworthy. Review code and the exact release diff. GitHub links navigate away from the local page when a visitor chooses them.

## Controls to verify separately

The checks above do not configure Google Cloud, Google Account or GitHub settings. The following are maintenance recommendations.

1. **Keep refresh access private.** Use a protected local account for manual exports and review [Advanced Protection](https://support.google.com/accounts/answer/7539956) with a passkey or security key and a backup sign-in method. Keep credentials, downloads and query job history outside the checkout. Leave project access off for public readers.
2. **Limit permissions.** Use a dedicated refresh identity with [BigQuery Job User](https://docs.cloud.google.com/bigquery/docs/running-queries) only on the designated job project and Data Viewer on the necessary tables and views, including underlying dependencies. SQL 13 independently reads retained Raw rows, so access to just a Serving view would be insufficient. Review inherited access as well as direct grants. A principal that can create jobs can submit other SQL independently of this project’s export script.
3. **Control repeat usage.** Confirm the [per-query maximum](https://docs.cloud.google.com/bigquery/docs/best-practices-costs) in Studio for each manual query. Set [project and per-user daily query quotas](https://docs.cloud.google.com/bigquery/docs/custom-quotas) against anticipated on-demand workloads and [billing alerts](https://docs.cloud.google.com/billing/docs/how-to/budgets) at thresholds below the available budget. Verify the recipients. Quotas are approximate. Alerts-only budgets do not stop spending. A single-query maximum cannot cap repeated jobs, ongoing storage or other services.
4. **Protect delivery.** Review [GitHub secret scanning](https://docs.github.com/en/code-security/concepts/secret-security/secret-scanning), push protection, branch rules and approval requirements for publishing. Keep public pull request workflows credential-free. If refresh automation becomes necessary, isolate it in a separately approved workflow and restrict [Workload Identity Federation](https://docs.cloud.google.com/iam/docs/workload-identity-federation-with-deployment-pipelines) to the intended repository and trusted ref. Use short-lived credentials and narrowly scoped permissions.
5. **Respond promptly to exposure.** Revoke the affected credential, review [BigQuery audit logs](https://docs.cloud.google.com/bigquery/docs/reference/auditlogs), job history and billing, and correct the public files before resuming releases. Removing a file from the latest commit leaves historical copies accessible. Review [key rotation](https://docs.cloud.google.com/iam/docs/key-rotation) for any remaining service account keys.
