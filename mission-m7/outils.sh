cd ~/mlops-cours-2026
ISVC_HOST=$(kubectl get isvc scoring-model -n scoring -o jsonpath='{.status.url}' | cut -d/ -f3)
PQ() { kubectl get --raw "/api/v1/namespaces/monitoring/services/kube-prom-stack-kube-prome-prometheus:9090/proxy/api/v1/query?query=$(python3 -c 'import sys,urllib.parse;print(urllib.parse.quote(sys.argv[1]))' "$1")"; }
alertes() { PQ "ALERTS{alertname=~\"$1\"}" | python3 -m json.tool; }
rps() { PQ 'sum(rate(http_requests_total{namespace="scoring",handler="/predict"}[5m])) or vector(0)' | python3 -m json.tool; }
trafic_on() { nohup uv run python monitoring/traffic.py --url http://localhost:30080 --host-header "$ISVC_HOST" --duration 0 > /tmp/normal.log 2>&1 & }
trafic_off() { pkill -f "monitoring/traffic.py"; }
drift() { J=manual-m7-$(date +%H%M); kubectl create job --from=cronjob/scoring-drift $J -n monitoring; sleep 45; kubectl logs -n monitoring job/$J | tail -5; }
