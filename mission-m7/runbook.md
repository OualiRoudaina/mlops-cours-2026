# Runbook : ScoringNoTraffic

## ScoringNoTraffic

**Signification** : l'API de scoring ne reçoit presque plus de requêtes sur `/predict`
(moins de 0,05 req/s depuis 5 minutes). Le service est sain, mais rien ne l'utilise : un
client amont est arrêté, coupé ou mal routé.

**Confirmer** : dashboard `scoring-overview` (panneau RPS) ; `kubectl get isvc,pods -n scoring` ;
journaux du client ou de la passerelle (Kourier).

**Agir** : vérifier le client amont et le routage (Host, URL, DNS) ; s'assurer que la passerelle
répond ; relancer le client. Si l'arrêt est volontaire (nuit, maintenance), mettre l'alerte en
silence dans Alertmanager.
