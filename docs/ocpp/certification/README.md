# OCTT-certificates

Makefile to generate the OCTT default certificates.

## Prerequisites

Generating these certificates should be done in a Unix (Linux/MacOS/WSL) environment with the following installed:

- [GNU Make](https://www.gnu.org/software/make/)
- [OpenSSL](https://www.openssl.org/) 3.x \*)
- [Java (JRE or JDK)](https://adoptium.net/en-GB/temurin/releases?version=11) >= 11
- [Python](https://www.python.org/) >= 3.2
- [zip](https://infozip.sourceforge.net/) (optional; only required for creating zip-files)

> \*) MacOS users: please make sure you install OpenSSL as the OS itself uses
> LibreSSL which won't work!.

## Operation

To discard all generated certificates, stores & directories run: `make distclean`

> You can combine multiple targets to e.g. re-generate certificates from scratch with e.g. 'make distclean octt_stores'

### Keys, Certificates & JKS stores not ISO15118-related

To generate all (non-ISO15118) certificate stores simply run: `make octt_stores`

> To get the stores, certificates & private keys in a zip-file similar to how OCTT exports them, you can run
> `make OCTT-certs.zip` instead. (Please note that `zip` is needed for that)

### ISO15118-specific Keys, Certificates & JKS stores

To (re)generate all ISO15118-related certificate stores simply run: `make init iso15118_stores OCSP_BASE_URL=<base url of your OCSP responder>`

> Please note that (re-)generating ISO15118 certificates requires a custom OCSP responder (referred to by OCSP_BASE_URL)
> for them to be able to be used

> Running `make init iso15118_stores ocsp_files.zip OCSP_BASE_URL=<base url of your OCSP responder>` will create a zip
> file with the stores, certificates & private keys (Please note that `zip` is needed for that)

### Parameters

Most of the properties of the certificates & stores can be set by adding them at the command-line or to the environment.

To set the hostname of the CSMS for example, you can do the following:

```shell
make octt_stores CSMS_HOST=csms.example.org
```

Amongst others, some of the most important properties are:

| Parameter            | Description                                            | Default value                              |
| -------------------- | ------------------------------------------------------ | ------------------------------------------ |
| CSMS_HOST            | hostname of the CSMS                                   | localhost                                  |
| CERT_COUNTRY         | countryName                                            | NL                                         |
| CERT_ORG             | organizationName                                       | Open Charge Alliance                       |
| CERT_ORG_UNIT        | organizationalUnitName                                 | OCTT                                       |
| CS_SERIAL            | serial number of a charging station                    | SerialNumber                               |
| CERT_CA_DAYS_VALID   | validity of CAs (in days)                              | 14600                                      |
| CERT_LEAF_DAYS_VALID | validity of leaf certificates (in days)                | 12800                                      |
| KEY_PASSWORD         | password for private keys                              | ocatool                                    |
| KEYSTORE_PASSWORD    | password for keystores & truststores                   | ocatool                                    |
| OCSP_BASE_URL        | base url for OCSP requests (for ISO15118 certificates) | **_NONE_** _Please pass when calling make_ |

> For a more complete view on which parameters can be set, please see the top part of the `Makefile`
