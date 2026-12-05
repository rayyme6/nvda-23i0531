# Verification evidence

This index distinguishes executed development checks from future instructor-controlled replay. The repository keeps original logs and historical commit references intact.

| Area | Evidence |
|---|---|
| Data | [Manifest](data_manifest.json), [validation tests](data_tests.txt), [fresh checkout](fresh_checkout.txt) |
| ML evaluation | [Metrics and split dates](ml_evaluation.json), [ML tests](ml_tests.txt) |
| Lifecycle | [Active model manifest](lifecycle/model_manifest.json), [run exports](lifecycle/run_exports/), [promotion log](lifecycle/promotions.jsonl), [verification](lifecycle_verification.txt) |
| CI/CD | [Initial registry failure](ci_first_run.txt), [successful retry](ci_success.txt), [replay integration](ci_replay.txt), [monitoring CI](ci_monitoring.txt) |
| Agent | [Mock replay evidence](mock_replay/), [adaptation traces](mock_replay/ci_adaptation.txt) |
| Local deployment | [74 passing tests](final_local_tests.txt), [healthy services](final_local_deployment.txt) |
| Alert delivery | [Slack verification counters](monitoring_slack.txt), [actual notification screenshot](slack_notification.png) |
| Kubernetes | [Successful scale and restart trace](kubernetes_ci.txt) |
| Public endpoint | [Recorded HTTPS responses](public_deployment.txt) |

The evaluation JSON describes historical out-of-sample metrics; mock replay traces are controlled local experiments. Neither establishes private replay performance. Seven-day continuous uptime is not yet demonstrated. The Slack screenshot is an actual capture, not an illustrative rendering.
