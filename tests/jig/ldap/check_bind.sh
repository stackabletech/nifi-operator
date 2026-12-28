#!/bin/sh
# Bind as the seeded user over both ports, from inside the OpenLDAP pod.
#
#   check_bind.sh <namespace> <password>
#
# ldaps:// names the pod rather than localhost, because the certificate is issued for the pod's
# names.
set -eu

NAMESPACE="$1"
PASSWORD="$2"
USER_DN="cn=integrationtest,ou=my users,dc=example,dc=org"
BASE="ou=my users,dc=example,dc=org"

ldapsearch -H ldap://localhost:1389 -D "$USER_DN" -w "$PASSWORD" -b "$BASE" > /dev/null
echo "[OK] $USER_DN binds over ldap://"

LDAPTLS_CACERT=/tls/ca.crt ldapsearch -H "ldaps://openldap-0.openldap.$NAMESPACE.svc.cluster.local:1636" \
  -D "$USER_DN" -w "$PASSWORD" -b "$BASE" > /dev/null
echo "[OK] $USER_DN binds over ldaps://"
