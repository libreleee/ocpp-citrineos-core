# Default Settings (to be overidden via the environment)

CERT_COUNTRY ?= NL
CERT_ORG ?= Open Charge Alliance
CERT_ORG_UNIT ?= OCTT

CERT_ROOT_CA ?= OCTT Root CA
CERT_ROOT_CA2 ?= ${CERT_ROOT_CA} 2
CERT_ROOT_CA_UNKNOWN ?= ${CERT_ROOT_CA} Unknown

CSMS_HOST ?= localhost
CS_SERIAL ?= SerialNumber

OCSP_BASE_URL :=

V2G_ROOT_CA ?= V2G Root CA
V2G_ORG_UNIT ?= $(CERT_ORG_UNIT) V2G
V2G_ORG ?= $(CERT_ORG)
V2G_COUNTRY ?= $(CERT_COUNTRY)
V2G_ROOT_OCSP_URL ?= $(OCSP_BASE_URL)/v2g_root

CPO_SUB1_CA ?= CPO SubCA 1
CPO_SUB2_CA ?= CPO SubCA 2
CPO_ORG_UNIT ?= $(CERT_ORG_UNIT) CPO
CPO_ORG ?= $(CERT_ORG)
CPO_COUNTRY ?= $(CERT_COUNTRY)
CPO_SUB1_OCSP_URL ?= $(OCSP_BASE_URL)/cpo_subca_1
CPO_SUB2_OCSP_URL ?= $(OCSP_BASE_URL)/cpo_subca_2
CPO_ID ?= OCA
CPO_SECCID ?= $(shell scripts/generate_id.py --seccid --country $(CPO_COUNTRY) --operator $(CPO_ID))

MO_ROOT_CA ?= MO Root CA
MO_SUB1_CA ?= MO SubCA 1
MO_SUB2_CA ?= MO SubCA 2
MO_ORG_UNIT ?= $(CERT_ORG_UNIT) MO
MO_ORG ?= $(CERT_ORG)
MO_COUNTRY ?= $(CERT_COUNTRY)
MO_ROOT_OCSP_URL ?= $(OCSP_BASE_URL)/mo_root
MO_SUB1_OCSP_URL ?= $(OCSP_BASE_URL)/mo_sub_1
MO_SUB2_OCSP_URL ?= $(OCSP_BASE_URL)/mo_sub_2
MO_ID ?= 0CA
MO_CONTRACT ?= $(shell scripts/generate_id.py --emaid --country $(MO_COUNTRY) --operator $(MO_ID))

CERT_CA_DAYS_VALID ?= 14600
CERT_LEAF_DAYS_VALID ?= 12800

# By default, don't add extra key usages; they'll be added for specific RSA certificates
# Please note that any extra key usages should be comma-prefixed and comma-separated
EXTRA_KEY_USAGES =

KEY_PASSWORD ?= ocatool
KEYSTORE_PASSWORD ?= ocatool
ZIP_OPTIONS ?= -x certs/ocsp* config/ocsp* privateKeys/ocsp*

export

DIRECTORIES := config privateKeys certs csrs jks_stores p12_stores


# list of all stores to be created for OCTT (default target)
octt_stores: init octt_main_stores octt_alt_stores octt_invalid_stores

OCTT-certs.zip: octt_stores
	zip -9v $@ jks_stores/* certs/* config/* p12_stores/* privateKeys/* Makefile README.md $(ZIP_OPTIONS)

octt_main_stores: jks_stores/rootca_keystore.jks \
					jks_stores/csms_keystore.jks \
					jks_stores/csms_truststore.jks \
					jks_stores/charging_station_keystore.jks \
					jks_stores/charging_station_truststore.jks

octt_alt_stores: jks_stores/rootca_2_keystore.jks \
					jks_stores/csms_keystore_2.jks

octt_invalid_stores: jks_stores/charging_station_expired_keystore.jks \
					jks_stores/charging_station_invalid_issuer_keystore.jks \
					jks_stores/charging_station_invalid_name_keystore.jks \
					jks_stores/charging_station_keystore_invalid.jks

iso15118_stores: jks_stores/charging_station_15118_keystore.jks \
					jks_stores/charging_station_15118_truststore.jks \
					jks_stores/csms_15118_keystore.jks \
					jks_stores/csms_15118_truststore.jks

# Leaf certficates with their dependencies (signing certificate)
# certificates not listed here will be self-signed
certs/csms_identification_rsa_cert.pem certs/csms_root_2_rsa_cert.pem certs/csms_rsa_cert.pem certs/csms_identification_invalid_expired_rsa_cert.pem certs/charging_station_rsa_cert.pem certs/charging_station_expired_rsa_cert.pem certs/charging_station_invalid_name_rsa_cert.pem certs/csms_root_2_rsa_cert.pem: certs/csms_root_rsa_cert.pem
certs/csms_identification_2_rsa_cert.pem certs/charging_station_2_rsa_cert.pem: certs/csms_root_2_rsa_cert.pem 
certs/csms_identification_ecdsa_cert.pem certs/csms_ecdsa_cert.pem certs/csms_identification_invalid_expired_ecdsa_cert.pem certs/csms_root_2_ecdsa_cert.pem certs/charging_station_ecdsa_cert.pem certs/charging_station_expired_ecdsa_cert.pem certs/charging_station_invalid_name_ecdsa_cert.pem certs/csms_root_2_ecdsa_cert.pem: certs/csms_root_ecdsa_cert.pem
certs/csms_identification_2_ecdsa_cert.pem certs/charging_station_2_ecdsa_cert.pem: certs/csms_root_2_ecdsa_cert.pem

certs/cpo_subca_1_ecdsa_cert.pem: certs/v2g_root_ecdsa_cert.pem
certs/cpo_subca_2_ecdsa_cert.pem: certs/cpo_subca_1_ecdsa_cert.pem
certs/v2g_identification_ecdsa_cert.pem: certs/cpo_subca_2_ecdsa_cert.pem

certs/mo_sub_1_ecdsa_cert.pem: certs/mo_root_ecdsa_cert.pem
certs/mo_sub_2_ecdsa_cert.pem: certs/mo_sub_1_ecdsa_cert.pem
certs/contract_cert_ecdsa_cert.pem certs/invalid_contract_ecdsa_cert.pem: certs/mo_sub_2_ecdsa_cert.pem

# Configuration for ISO 15118 CPO OCSP Listeners (used to generage the index file)
v2g_root_ecdsa.ocsp_index: certs/cpo_subca_1_ecdsa_cert.pem
cpo_subca_1_ecdsa.ocsp_index: certs/cpo_subca_2_ecdsa_cert.pem
cpo_subca_2_ecdsa.ocsp_index: certs/v2g_identification_ecdsa_cert.pem
mo_root_ecdsa.ocsp_index: certs/mo_sub_1_ecdsa_cert.pem
mo_sub_1_ecdsa.ocsp_index: certs/mo_sub_2_ecdsa_cert.pem
mo_sub_2_ecdsa.ocsp_index: certs/contract_cert_ecdsa_cert.pem certs/invalid_contract_cert_ecdsa_cert.pem

ocsp_files.zip: v2g_root_ecdsa.ocsp cpo_subca_1_ecdsa.ocsp cpo_subca_2_ecdsa.ocsp mo_root_ecdsa.ocsp mo_sub_1_ecdsa.ocsp mo_sub_2_ecdsa.ocsp
	zip -9v $@ $(^:.ocsp=.ocsp_index) $(patsubst %,certs/%,$(^:.ocsp=_cert.pem)) $(patsubst %,certs/ocsp-%,$(^:.ocsp=_cert.pem)) $(patsubst %,privateKeys/ocsp-%,$(^:.ocsp=_key.pem)) jks_stores/*_15118_* certs/contract_cert_ecdsa_cert.pem certs/invalid_contract_cert_ecdsa_cert.pem privateKeys/contract_cert_ecdsa_key.pem privateKeys/invalid_contract_cert_ecdsa_key.pem

# Keystores and Truststores with their dependencies (.p12 and .pem files to be included)
jks_stores/rootca_keystore.jks: $(patsubst %,p12_stores/csms_root_%.p12,rsa ecdsa)
jks_stores/csms_keystore.jks: $(patsubst %,p12_stores/csms_identification_%.p12,rsa ecdsa) $(patsubst %,certs/csms_root_%_cert.pem,rsa ecdsa)
jks_stores/csms_truststore.jks: $(foreach cert,csms_root mfg_root,$(patsubst %,certs/$(cert)_%_cert.pem,rsa ecdsa))
jks_stores/charging_station_keystore.jks: $(patsubst %,p12_stores/charging_station_%.p12,rsa ecdsa)
jks_stores/charging_station_truststore.jks: $(foreach cert,csms_root mfg_root,$(patsubst %,certs/$(cert)_%_cert.pem,rsa ecdsa))

jks_stores/rootca_2_keystore.jks: $(patsubst %,p12_stores/csms_root_2_%.p12,rsa ecdsa) $(patsubst %,p12_stores/csms_root_%.p12,rsa ecdsa)
jks_stores/csms_keystore_2.jks: $(patsubst %,p12_stores/csms_identification_2_%.p12,rsa ecdsa) $(patsubst %,certs/csms_root_2_%_cert.pem,rsa ecdsa)

jks_stores/charging_station_expired_keystore.jks: $(patsubst %,p12_stores/charging_station_expired_%.p12,rsa ecdsa)
jks_stores/charging_station_invalid_issuer_keystore.jks: $(patsubst %,p12_stores/charging_station_invalid_issuer_%.p12,rsa ecdsa)
jks_stores/charging_station_invalid_name_keystore.jks: $(patsubst %,p12_stores/charging_station_invalid_name_%.p12,rsa ecdsa)
jks_stores/charging_station_keystore_invalid.jks: $(foreach cert,charging_station_expired charging_station_invalid_issuer charging_station_invalid_name,$(patsubst %,p12_stores/$(cert)_%.p12,rsa ecdsa))

jks_stores/csms_15118_keystore.jks: p12_stores/cpo_subca_2_ecdsa.p12 $(patsubst %,certs/%_ecdsa_cert.pem,v2g_root cpo_subca_1)
jks_stores/csms_15118_truststore.jks: $(patsubst %,certs/%_ecdsa_cert.pem,v2g_root mo_root)
jks_stores/charging_station_15118_keystore.jks: p12_stores/v2g_identification_ecdsa.p12 $(patsubst %,certs/%_ecdsa_cert.pem,v2g_root cpo_subca_1 cpo_subca_2)
jks_stores/charging_station_15118_truststore.jks: $(patsubst %,certs/%_ecdsa_cert.pem,v2g_root mo_root mo_sub_1 mo_sub_2 contract_cert)


# Dynamic configuration overrides
certs/v2g_identification_%_ecdsa_cert.pem: CPO_SECCID=$(shell scripts/generate_id.py --seccid --country $(CPO_COUNTRY) --operator $(CPO_ID) --checksum $(word 3,$(subst _, ,$@)))
certs/contract_cert_%_ecdsa_cert.pem: MO_CONTRACT=$(shell scripts/generate_id.py --emaid --country $(MO_COUNTRY) --operator $(MO_ID) --checksum $(word 3,$(subst _, ,$@)))
certs/invalid_contract_cert_ecdsa_cert.pem: MO_CONTRACT=$(shell scripts/generate_id.py --emaid --country $(MO_COUNTRY) --operator $(MO_ID))

# Do not delete generated keys and certificates when created as intermediate step
.SECONDARY:
.PRECIOUS: config/%.cnf privateKeys/%_rsa_key.pem privateKeys/%_ecdsa_key.pem csrs/%_rsa.pem csrs/%_ecdsa.pem certs/%_rsa_cert.pem certs/%_ecdsa_cert.pem


# Templates being reused
config/csms_root_2.cnf: templates/csms_root.cnf
	sed -E "s/ENV::CERT_ROOT_CA/ENV::CERT_ROOT_CA2/" < $? > $@
config/csms_identification_%.cnf: templates/csms_identification.cnf
	cp $? $@
config/charging_station_invalid_name: templates/charging_station.cnf
	sed -E "s/^\s*(commonName.*[^\s])/\1 2/" < $? > $@
config/charging_station_%.cnf: templates/charging_station.cnf
	cp $? $@
config/v2g_identification_%.cnf: templates/v2g_identification.cnf
	cp $? $@
config/contract_cert_%.cnf: templates/contract_cert.cnf
	cp $? $@
config/invalid_contract_cert.cnf: templates/contract_cert.cnf
	cp $? $@
config/ocsp-v2g_root.cnf: templates/ocsp-signer.cnf
	sed -E "s/ENV::OCSP/ENV::V2G/" < $? > $@
config/ocsp-cpo_subca_1.cnf: templates/ocsp-signer.cnf
	sed -E "s/ENV::OCSP/ENV::CPO/;s/CPO_ROOT_CA/CPO_SUB1_CA/" < $? > $@
config/ocsp-cpo_subca_2.cnf: templates/ocsp-signer.cnf
	sed -E "s/ENV::OCSP/ENV::CPO/;s/CPO_ROOT_CA/CPO_SUB2_CA/" < $? > $@
config/ocsp-mo_root.cnf: templates/ocsp-signer.cnf
	sed -E "s/ENV::OCSP/ENV::MO/" < $? > $@
config/ocsp-mo_sub_1.cnf: templates/ocsp-signer.cnf
	sed -E "s/ENV::OCSP/ENV::MO/;s/MO_ROOT_CA/MO_SUB1_CA/" < $? > $@
config/ocsp-mo_sub_2.cnf: templates/ocsp-signer.cnf
	sed -E "s/ENV::OCSP/ENV::MO/;s/MO_ROOT_CA/MO_SUB2_CA/" < $? > $@


# Generic rules

# Generate a config from a template
config/%.cnf: templates/%.cnf
	cp $? $@

# generate an ECDSA private key
privateKeys/%_ecdsa_key.pem:
	openssl ecparam -genkey -name prime256v1 | openssl ec -aes-128-cbc -out $@ $(if $(KEY_PASSWORD),-passout env:KEY_PASSWORD) -out $@

# generate an RSA private key
privateKeys/%_rsa_key.pem:
	openssl genrsa -aes128 $(if $(KEY_PASSWORD),-passout env:KEY_PASSWORD) -out $@ 2048

# generate an ECDSA Certificate Signing request
csrs/%_rsa.csr: privateKeys/%_rsa_key.pem config/%.cnf
	CERT_ALGORITHM=RSA openssl req -new -key $< -out $@ -config $(word 2,$^) $(if $(KEY_PASSWORD),-passin env:KEY_PASSWORD)

# generate an ECDSA Certificate Signing request
csrs/%_ecdsa.csr: privateKeys/%_ecdsa_key.pem config/%.cnf
	CERT_ALGORITHM=ECDSA openssl req -new -key $< -out $@ -config $(word 2,$^) $(if $(KEY_PASSWORD),-passin env:KEY_PASSWORD)

# generate an RSA Certificate
certs/%_rsa_cert.pem: csrs/%_rsa.csr config/%.cnf
	# Add keyEncipherment key usage for templates which allow them to be added
	EXTRA_KEY_USAGES=,keyEncipherment CERT_ALGORITHM=RSA openssl x509 -req -in $< -extfile $(word 2,$^) -extensions ext $(if $(word 3,$^),-CA $(word 3,$^) -CA,$(if $(findstring /ocsp-,$@),-CA $(subst /ocsp-,/,$@) -CA,-sign))key $(subst certs/,privateKeys/,$(subst _cert.pem,_key.pem,$(firstword $(word 3,$^) $(subst /ocsp-,/,$@)))) $(if $(KEY_PASSWORD),-passin env:KEY_PASSWORD) -sha256 -out $@ -days $(if $(findstring expired,$@),0,$(if $(word 3,$^),$(CERT_LEAF_DAYS_VALID),$(CERT_CA_DAYS_VALID)))

# generate an ECSSA Certificate
certs/%_ecdsa_cert.pem: csrs/%_ecdsa.csr config/%.cnf
	CERT_ALGORITHM=ECDSA openssl x509 -req -in $< -extfile $(word 2,$^) -extensions ext $(if $(word 3,$^),-CA $(word 3,$^) -CA,$(if $(findstring /ocsp-,$@),-CA $(subst /ocsp-,/,$@) -CA,-sign))key $(subst certs/,privateKeys/,$(subst _cert.pem,_key.pem,$(firstword $(word 3,$^) $(subst /ocsp-,/,$@)))) $(if $(KEY_PASSWORD),-passin env:KEY_PASSWORD) -sha256 -out $@ -days $(if $(findstring expired,$@),0,$(if $(word 3,$^),$(CERT_LEAF_DAYS_VALID),$(CERT_CA_DAYS_VALID)))

# generate a .der file from a .pem
%.der: %.pem
	openssl x509 -inform PEM -in $? -outform DER -out $@

# generate an P12 for a private key amd cert
p12_stores/%.p12: privateKeys/%_key.pem certs/%_cert.pem
	openssl pkcs12 -export -inkey $< -in $(word 2,$^) $(if $KEY_PASSWORD, -passin env:KEY_PASSWORD) -passout env:KEYSTORE_PASSWORD -out $@

# generate an JKS keystore or truststore
jks_stores/%.jks:
	rm -f $@
	$(foreach k, $(filter %.p12, $^),keytool -importkeystore -noprompt \
		-srckeystore $k -srcstoretype PKCS12 -srcstorepass:env KEYSTORE_PASSWORD -srcalias 1 \
		-destkeystore $@ -deststoretype JKS -deststorepass:env KEYSTORE_PASSWORD -destalias $(notdir $(basename $k));)
	$(foreach c, $(filter %.pem, $^),keytool -importcert -noprompt \
		-keystore $@ -storetype JKS -alias $(patsubst %_cert,%,$(notdir $(basename $c))) -file $c -storepass:env KEYSTORE_PASSWORD;)

# Generate the OpenSSL index for the OCSP responder based on dependencies defined for target above
%.ocsp_index:
	$(if $^,,$(error no dependencies defined for $@ to include in the index file))
	rm -f $@
	$(foreach c, $^, openssl x509 -in $c -noout -dateopt iso_8601  -startdate -serial -subject | sed -E '/^notBefore=/s/[- :]//g; s/Z/Z\t/; s/^notBefore=|^serial=//; /^subject=/s/, +/\//g; s/^subject=/unknown\t\//' | tr '\n' '\t' | sed "s/^/$(if $(findstring invalid,$c),R,V)\t/;s/\t$$/\n/" >> $@;)


%.ocsp: %.ocsp_index certs/%_cert.pem certs/ocsp-%_cert.pem
	# Done

# Start a OpenSSL OCSP responder for the index file requested for testing
%.responder: %.ocsp_index certs/%_cert.pem certs/ocsp-%_cert.pem
	openssl ocsp -nmin 10  -port 8080 -index $< -CA certs/$(subst _ocsp_,_,$(@:.responder=.pem)) -rsigner certs/$(@:.responder=_cert.pem) -rkey privateKeys/$(@:.responder=_key.pem) $(if $(KEY_PASSWORD),-passin env:KEY_PASSWORD)

ocsp_test_v2g_root:
	openssl ocsp -issuer certs/v2g_root_ecdsa_cert.pem  -cert certs/cpo_subca_1_ecdsa_cert.pem -url http://localhost:8080/ -CAfile certs/v2g_root_ecdsa_cert.pem

ocsp_test_contract:
	openssl ocsp -issuer certs/mo_sub_2_ecdsa_cert.pem  -cert certs/contract_cert_ecdsa_cert.pem -url http://localhost:8080/ -CAfile certs/mo_root_ecdsa_cert.pem -CAfile certs/mo_sub_1_ecdsa_cert.pem


# Generic rule to generate all directories needed:
$(DIRECTORIES):
	mkdir -p $@

# Call this when initializing the folder
init: $(DIRECTORIES)

clean:
	rm -f jks_stores/*.jks p12_stores/*.p12 */*.der *.ocsp_index *.zip

distclean: clean
	rm -rf $(DIRECTORIES)