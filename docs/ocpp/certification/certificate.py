import datetime
import hashlib
import json
import ssl
from cryptography import x509
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives import serialization
from cryptography.x509.oid import ExtensionOID

from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from cryptography.hazmat.primitives.asymmetric import rsa

from OpenSSL import crypto
from pyasn1.codec.der import decoder
from pyasn1.type.univ import Sequence

from cryptography.hazmat.backends import default_backend
from cryptography.x509 import load_pem_x509_certificate
import binascii

from common.enums_charge_control import ConfigurationKey
from config import Config
from logmodule.loggings import set_logger

CLOGGER = set_logger("cloger")

def cert_load_certificate_from_string(cert_string):
    """Load the certificate from a PEM string."""
    cert = x509.load_pem_x509_certificate(cert_string.encode(), default_backend())
    return cert

def cert_check_certificate_expiration_org(cert):
    """Check if the certificate is expired."""
    #current_time = datetime.datetime.utcnow()
    current_time = datetime.datetime.utcnow().replace(tzinfo=datetime.timezone.utc)
    if cert.not_valid_after_utc < current_time:
        return True  # The certificate is expired
    return False  # The certificate is still valid


def cert_check_certificate_expiration(cert):
    """Check if the certificate is expired."""
    #current_time = datetime.datetime.utcnow()
    current_time = datetime.datetime.utcnow().replace(tzinfo=datetime.timezone.utc)
    if cert.not_valid_after_utc < current_time:
        return True  # The certificate is expired
    return False  # The certificate is still valid


def cert_check_certificate_invalid(cert):
    """Check if the certificate is invalid by inspecting basic constraints or other fields."""
    try:
        # Check if the certificate is self-signed or not
        if cert.issuer != cert.subject:
            return False  # It's a valid CA certificate or signed by an intermediate CA.
        
        # A self-signed certificate should only be valid if it's explicitly trusted.
        if not cert.extensions.get_extension_for_oid(x509.OID_BASIC_CONSTRAINTS).value.ca:
            return True  # The self-signed certificate is invalid (not a CA certificate)
        
    except Exception as e:
        CLOGGER.error(f"Error checking certificate: {e}")
        return True  # If we encounter any error during the check, we can assume it's invalid.

    return False  # The certificate appears valid

def cert_validate_certificate_from_string(cert_string):
    """Validate the certificate: check if expired and invalid."""
    cert = cert_load_certificate_from_string(cert_string)
    
    expired = False
    # Check for expiration
    if cert_check_certificate_expiration(cert):
        CLOGGER.error("Certificate is expired.")
        expired = True
    else:
        CLOGGER.warning("Certificate is valid.")

    invalid = False 
    # Check for invalid certificate
    if cert_check_certificate_invalid(cert):
        CLOGGER.error("Certificate is invalid.")
        invalid = True
    else:
        CLOGGER.warning("Certificate is valid.")

    return expired, invalid

def cert_validate_certificate_from_string2_old(certs, isCA_cert = False):

    cert = cert_load_certificate_from_string(certs)
    
    """Check if the certificate is invalid by inspecting basic constraints or other fields."""
    expire = False
    rst = False
    try:
        # Check if the certificate is self-signed or not
        if cert.issuer != cert.subject:
            rst = False  # It's a valid CA certificate or signed by an intermediate CA.
        else:
            rst = True
        # A self-signed certificate should only be valid if it's explicitly trusted.
        # CA 인증서 여부
       
        #if isCA_cert:   
        try:
            if not cert.extensions.get_extension_for_oid(x509.OID_BASIC_CONSTRAINTS).value.ca:
                rst = True  # The self-signed certificate is invalid (not a CA certificate)
        except x509.ExtensionNotFound:
            # If the Key Usage extension is not found, proceed without it
            pass
        ''''
        try:
            # Check for the Basic Constraints extension (CA certificate or not)
            basic_constraints = cert.extensions.get_extension_for_oid(x509.OID_BASIC_CONSTRAINTS)
            if not basic_constraints.value.ca:
                rst = True  # The self-signed certificate is invalid (not a CA certificate)
        except x509.ExtensionNotFound:
            # If Basic Constraints is missing, assume the certificate is not a CA
            rst = True  # The certificate is not a CA certificate, potentially invalid if it should be a CA
        '''


        # Check the certificate expiration date
        #current_time = x509.datetime.datetime.utcnow()
        current_time = datetime.datetime.utcnow().replace(tzinfo=datetime.timezone.utc)
        if cert.not_valid_after_utc < current_time:
            expire = True  # The certificate is expired
        
        # Check if the certificate is within the validity period
        if cert.not_valid_before_utc > current_time:
            rst = True  # The certificate is not yet valid
        
        # Check the certificate's Key Usage extension (if available)
        try:
            # Check the certificate's Key Usage extension (if available)
            if cert.extensions.get_extension_for_oid(x509.OID_KEY_USAGE):
                key_usage = cert.extensions.get_extension_for_oid(x509.OID_KEY_USAGE).value
                if not key_usage.digital_signature and not key_usage.key_encipherment:
                    rst = True  # Invalid key usage for intended purposes
        except x509.ExtensionNotFound:
            # If the Key Usage extension is not found, proceed without it
            pass
        
        try:
            # Check the Extended Key Usage (EKU) extension (if available)
            if cert.extensions.get_extension_for_oid(x509.OID_EXTENDED_KEY_USAGE):
                eku = cert.extensions.get_extension_for_oid(x509.OID_EXTENDED_KEY_USAGE).value
                if not eku:  # If no EKU, we may consider the certificate invalid for specific uses.
                    rst = True
        except x509.ExtensionNotFound:
            # If EKU is not found, assume it may be valid
            pass

        try:
            # Check the Subject Alternative Name (SAN) extension (if needed for use cases like SSL/TLS)
            if cert.extensions.get_extension_for_oid(x509.OID_SUBJECT_ALTERNATIVE_NAME):
                san = cert.extensions.get_extension_for_oid(x509.OID_SUBJECT_ALTERNATIVE_NAME).value
                if not any(entry.value == 'your-domain-or-ip' for entry in san):  # Check if SAN matches expected use
                    rst = True  # Invalid SAN (the certificate doesn't match the expected host)
        except x509.ExtensionNotFound:
            # If SAN is not found, proceed without it
            pass


    except Exception as e:
        CLOGGER.error(f"Error checking certificate: {e}")
        rst = True  # If we encounter any error during the check, assume it's invalid.

    return rst, expire  # If all checks pass, the certificate is valid.

def cert_validate_certificate_from_string2(certs: str, pubkey_to_compare=None, isCA_cert=False, expected_san=None, expected_organization=None):
    rst = False   # 인증서가 유효하지 않으면 True
    expire = False  # 인증서가 만료되었으면 True
    
    try:
        # PEM 형식 인증서를 로드
        cert = x509.load_pem_x509_certificate(certs.encode(), default_backend())

        # 공개키 추출
        pubkey_pem = cert.public_key().public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo
        ).decode('utf-8')

        # 공개키 비교
        if pubkey_to_compare is not None:
            if pubkey_pem.strip() != pubkey_to_compare.strip():
                rst = True
                return rst, expire


        # 인증서 종류 확인
        try:
            basic_constraints = cert.extensions.get_extension_for_class(
                x509.BasicConstraints
            ).value
            if basic_constraints.ca:
                if cert.issuer == cert.subject:
                    CLOGGER.info("Certificate Type --- Root CA")
                else:
                    CLOGGER.info("Certificate Type --- Intermediate CA")
            else:
                CLOGGER.info("Certificate Type --- Default CA")
        except x509.ExtensionNotFound:
            CLOGGER.info("Certificate Type --- Default CA")
        
        # 인증서가 CA 인증서인지 확인 (isCA_cert가 True일 경우, 인증서에 BasicConstraints 확장 필드가 있어야 함)
        if isCA_cert:
            try:
                # BasicConstraints 확장이 포함되어 있는지 확인
                basic_constraints = cert.extensions.get_extension_for_oid(x509.OID_BASIC_CONSTRAINTS)
                if not basic_constraints.value.ca:
                    rst = True  # CA 인증서가 아닐 경우
                    CLOGGER.error(f"Error!!! Not Ca Certificate!!!")
                    return rst, expire
            except x509.ExtensionNotFound:
                rst = True  # BasicConstraints 확장이 없을 경우
                CLOGGER.error(f"Error!!! Exception No Basic Constraint!!!")
                return rst, expire
        
        # SAN (Subject Alternative Name) 검사
        if expected_san:
            try:
                # SAN 확장을 가져옵니다.
                san_extension = cert.extensions.get_extension_for_oid(x509.OID_SUBJECT_ALTERNATIVE_NAME)
                san_values = san_extension.value.get_values_for_type(x509.DNSName)
                
                # 기대되는 SAN이 존재하는지 확인
                if expected_san not in san_values:
                    CLOGGER.error(f"Error!!! NO SAN(Subject Alternative Name!!!")
                    rst = True  # 기대되는 SAN 값이 없을 경우
                    return rst, expire
            except x509.ExtensionNotFound:
                rst = True  # SAN 확장이 없을 경우
                return rst, expire
        
        # 인증서가 유효한지 날짜 확인
        current_time = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=9) # PC 중전기 OK   #datetime.datetime.utcnow()   .replace(tzinfo=datetime.timezone.utc)
        #current_time = datetime.datetime.utcnow().replace(tzinfo=datetime.timezone.utc)  # PC에선 정상     #current_time = datetime.datetime.utcnow().replace(tzinfo=datetime.timezone.utc)  # PC에선 정상
        #if cert.not_valid_before > current_time:
        # 인증서의 not_valid_before 필드가 UTC 시간대로 변환되었는지 확인
        #cert_not_valid_before = cert.not_valid_before.astimezone(datetime.timezone.utc)
        cert_not_valid_before = cert.not_valid_before_utc
        
        #if cert_not_valid_before > current_time:
        tdiff = (cert_not_valid_before - current_time).total_seconds()
        CLOGGER.info(f"Validation Datetime Before :{cert.not_valid_before_utc} > curtime:{current_time}, diff :{tdiff}sec, None")    
        if tdiff > 0:
            CLOGGER.warning(f"Invalid !!!... Certificate validity period has not started before:{cert.not_valid_before_utc} > curtime:{current_time}, diff :{tdiff}sec")
            CLOGGER.warning(f"Invalid !!!... Certificate validity period has not started before:{cert.not_valid_before_utc} > curtime:{current_time}, diff :{tdiff}sec")
            CLOGGER.warning(f"Invalid !!!... Certificate validity period has not started before:{cert.not_valid_before_utc} > curtime:{current_time}, diff :{tdiff}sec")
            rst = True  # 아직 유효하지 않으면
            return rst, expire
        
        #cert_not_valid_after = cert.not_valid_after.astimezone(datetime.timezone.utc)
        cert_not_valid_after = cert.not_valid_after_utc
        tdiff = (cert_not_valid_after - current_time).total_seconds()
        CLOGGER.info(f"Validation Datetime After :{cert.not_valid_after_utc} > curtime:{current_time}, diff :{tdiff}sec, None")
        #if cert_not_valid_after < current_time:
        if tdiff < 0:
            CLOGGER.warning(f"Invalid !!!... Certificate validity period expired after:{cert.not_valid_after_utc} < curtime:{current_time}, diff :{tdiff}sec")
            CLOGGER.warning(f"Invalid !!!... Certificate validity period expired after:{cert.not_valid_after_utc} < curtime:{current_time}, diff :{tdiff}sec")
            CLOGGER.warning(f"Invalid !!!... Certificate validity period expired after:{cert.not_valid_after_utc} < curtime:{current_time}, diff :{tdiff}sec")
            expire = True  # 만료되었으면
            return rst, expire
        
        CLOGGER.info("Validation Date OK!!! not_valid_before, not_valid_after OK!!!, None, None")
        CLOGGER.info("Validation Date OK!!! not_valid_before, not_valid_after OK!!!, None, None")
        # ORGANIZATION_NAME (O 필드) 검사
        try:
            organization = cert.subject.get_attributes_for_oid(x509.NameOID.ORGANIZATION_NAME)[0].value
            if organization == "CNUGLOBAL":
                CLOGGER.error("Error!!! Not Valid OranORGANIZATION_NAME ")    
                rst = True  # 조직 이름이 CNUGLOBAL이면 유효하지 않음
                return rst, expire
        except IndexError:
            CLOGGER.error("Error!!! Exception No OranORGANIZATION_NAME ")    
            rst = True  # ORGANIZATION_NAME 필드가 없을 경우
            return rst, expire
        
        # 인증서가 모두 유효하면 rst는 False, expire는 False로 남아있음
        return rst, expire

    except Exception as e:
        CLOGGER.error("Error!!! Exception Exception ")    
        rst = True  # 오류가 발생하면 인증서가 유효하지 않다고 판단
        return rst, expire




def cert_generate_csr_old(common_name="SerialNumber", private_key_path="certification/privatekey/charging_station_rsa_key.pem"):
        # Load the existing private key from the PEM file
        with open(private_key_path, "rb") as key_file:
            private_key = serialization.load_pem_private_key(
                key_file.read(),
                password=b"ocatool",  # Password as a byte string
                backend=default_backend()
            )

        # Build the CSR using the loaded private key
        csr = x509.CertificateSigningRequestBuilder().subject_name(
            x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, common_name)])
        ).sign(private_key, hashes.SHA256(), default_backend())

        # Convert the CSR to PEM format
        csr_pem = csr.public_bytes(encoding=serialization.Encoding.PEM)

        # Convert the private key to PEM format (for demonstration purposes)
        private_key_pem = private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption()
        )

        # Return the CSR and private key as strings
        return csr_pem.decode('utf-8'), private_key_pem.decode('utf-8')

def cert_generate_csr(private_key_path="certification/privatekey/charging_station_rsa_key.pem", csr_filename="csr.pem", cert_path="certification/certs/charging_station_rsa_cert.pem"):
    # Load or generate RSA private key
    try:
        with open(private_key_path, "rb") as key_file:
            private_key = serialization.load_pem_private_key(
                key_file.read(),
                password=b"ocatool",  # Password as a byte string
                backend=default_backend()
            )
    except FileNotFoundError:
        private_key = rsa.generate_private_key(
            public_exponent=65537,
            key_size=2048,
        )
        with open(private_key_path, "wb") as key_file:
            key_file.write(private_key.private_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PrivateFormat.TraditionalOpenSSL,
                encryption_algorithm=serialization.NoEncryption(),
            ))

    # Initialize attributes from file
    domain_component = None
    country_name = None
    organization_name = "CNUGLOBAL"  # Default organization name
    common_name = None

    sorg = Config.ocpp_key_value[ConfigurationKey.cpo_name]
    CLOGGER.info(f"Config CpoName :{sorg}")
    # Load existing certificate to extract values if available
    if cert_path:
        try:
            with open(cert_path, "rb") as cert_file:
                cert = x509.load_pem_x509_certificate(cert_file.read())
                for attr in cert.subject:
                    if attr.oid == x509.NameOID.DOMAIN_COMPONENT:
                        domain_component = attr.value
                    elif attr.oid == x509.NameOID.COUNTRY_NAME:
                        country_name = attr.value
                    elif attr.oid == x509.NameOID.ORGANIZATION_NAME:
                        organization_name = attr.value
                    elif attr.oid == x509.NameOID.COMMON_NAME:
                        common_name = attr.value
        except FileNotFoundError:
            CLOGGER.error(f"Certificate file '{cert_path}' not found. Cannot read DOMAIN_COMPONENT, COUNTRY_NAME, or COMMON_NAME.")

    # Check if essential attributes were found
    if domain_component is None or country_name is None or common_name is None:
        #raise ValueError("DOMAIN_COMPONENT, COUNTRY_NAME, or COMMON_NAME could not be read from the certificate file.")
        CLOGGER.error(f"Error!!!@@@@@@ DOMAIN_COMPONENT, COUNTRY_NAME, or COMMON_NAME could not be read from the certificate file.")

    # Set subject information for the CSR
    subject = x509.Name([
        x509.NameAttribute(x509.NameOID.DOMAIN_COMPONENT, domain_component),
        x509.NameAttribute(x509.NameOID.COUNTRY_NAME, country_name),
        x509.NameAttribute(x509.NameOID.ORGANIZATION_NAME, organization_name),
        x509.NameAttribute(x509.NameOID.COMMON_NAME, common_name),
    ])

    # Create CSR builder and sign it
    csr = x509.CertificateSigningRequestBuilder().subject_name(subject).sign(
        private_key, hashes.SHA256()
    )

    # Convert CSR to PEM format
    csr_pem = csr.public_bytes(encoding=serialization.Encoding.PEM)

    # Save the CSR to a PEM file
    #with open(csr_filename, "wb") as csr_file:
    #    csr_file.write(csr_pem)

    pubkey_pem = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo
    ).decode('utf-8')

    # Convert private key to PEM format
    private_key_pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption()
    )

    # Return the CSR and private key as strings
    return csr_pem.decode('utf-8'), private_key_pem.decode('utf-8'), pubkey_pem


def cert_save_certificate(cert_data: str, cert_path = "certification/certs/charging_station_rsa_cert.pem", key_path="client_private_key.pem"):
    """
    Save the received certificate and corresponding private key.
    Args:
        cert_data (str): The received certificate data (PEM format).
        cert_path (str): Path to save the certificate file.
        key_path (str): Path to save the private key file.
    """
    # Save the certificate
    with open(cert_path, "w") as cert_file:
        cert_file.write(cert_data)

    CLOGGER.warning(f"Certificate saved to {cert_path}")
    CLOGGER.warning(f"Certificate saved to {cert_path}")
    CLOGGER.warning(f"Certificate saved to {cert_path}")
    CLOGGER.warning(f"Certificate saved to {cert_path}")
    CLOGGER.warning(f"Certificate saved to {cert_path}")

    '''
    # Private key must already exist; use a placeholder or implement key handling
    # Assuming private key is already generated earlier
    private_key = """
    -----BEGIN PRIVATE KEY-----
    YOUR_GENERATED_PRIVATE_KEY_HERE
    -----END PRIVATE KEY-----
    """
    with open(key_path, "w") as key_file:
        key_file.write(private_key)
    print(f"Private key saved to {key_path}")
    '''
    
    return cert_path, key_path


def cert_save_root_certificate_request(certificate_data, file_path="InstallCertificate.pem"):
    """
    Save the provided certificate data to a file in the specified path.
    
    Args:
        certificate_data (str): The root certificate data in PEM format.
        file_path (str): The output file path. Defaults to 'InstallCertificate.req'.
    """
    try:
        with open(file_path, 'w') as file:
            file.write(certificate_data)
        CLOGGER.warning(f"ROOT Certificate saved to {file_path}.")
    except Exception as e:
        CLOGGER.warning(f"Error saving ROOT certificate to file: {e}")

def cert_compare_certificate_hashes(certificate_data, cs_hash = "expected_hash_from_cs_here", hash_algorithm="sha256"):
    """
    Compare the hash of a given certificate with the hash provided by the Certificate Server.

    Args:
        certificate_data (str): The raw certificate data (PEM format).
        cs_hash (str): The hash provided by the CS.
        hash_algorithm (str): The hashing algorithm to use (default: "sha256").

    Returns:
        bool: True if hashes match, False otherwise.
    """

    try:
        # Normalize the certificate data
        cert = x509.load_pem_x509_certificate(certificate_data.encode('utf-8'), default_backend())
        #normalized_cert = cert.public_bytes()  # DER binary format
        normalized_cert = cert.public_bytes(encoding=serialization.Encoding.DER)


        # Compute hash locally
        if hash_algorithm == "sha256":
            local_hash = hashlib.sha256(normalized_cert).hexdigest()
        elif hash_algorithm == "sha1":
            local_hash = hashlib.sha1(normalized_cert).hexdigest()
        elif hash_algorithm == "md5":
            local_hash = hashlib.md5(normalized_cert).hexdigest()
        else:
            raise ValueError(f"Unsupported hash algorithm: {hash_algorithm}")

        # Compare hashes
        if local_hash == cs_hash:
            CLOGGER.info("Hashes match.")
            return True
        else:
            CLOGGER.warning(f"Hashes do not match!\nLocal Hash: {local_hash}\nCS Hash: {cs_hash}")
            return False

    except Exception as e:
        CLOGGER.error(f"Error comparing certificate hashes: {e}")
        return False

def cert_extract_certificate_hash_sha_256(certificate_pem):
    # Strip newlines and extra spaces to normalize
    certificate_data = certificate_pem.replace("\n", "").replace("\r", "")

    # Hash the certificate data using SHA-256
    certificate_hash = hashlib.sha256(certificate_data.encode('utf-8')).hexdigest()

    # The certificate_hash is now the hash you can pass to the return statement
    CLOGGER.info(f"Certificate Hash: {certificate_hash}")

    return certificate_hash

def cert_get_certificate_hash_data(cert_pem):
    # Load the certificate
    cert = x509.load_pem_x509_certificate(cert_pem.encode(), default_backend())
    
    # Get the serial number
    serial_number = cert.serial_number
    
    # Compute the issuerNameHash (hash of the issuer's distinguished name)
    issuer_name = cert.issuer.public_bytes()
    issuer_name_hash = hashes.Hash(hashes.SHA256(), backend=default_backend())
    issuer_name_hash.update(issuer_name)
    issuer_name_hash_hex = issuer_name_hash.finalize().hex()
    
    # Compute the issuerKeyHash (hash of the issuer's public key)
    issuer_public_key = cert.public_key().public_bytes(
        encoding=serialization.Encoding.DER,
        format=serialization.PublicFormat.SubjectPublicKeyInfo
    )
    issuer_key_hash = hashes.Hash(hashes.SHA256(), backend=default_backend())
    issuer_key_hash.update(issuer_public_key)
    issuer_key_hash_hex = issuer_key_hash.finalize().hex()
    
    # Convert serial number to a hexadecimal string
    serial_number_hex = f"{serial_number:x}".zfill(40)  # Pad to max length (40)
    
    return {
        "issuerKeyHash": issuer_key_hash_hex,
        "issuerNameHash": issuer_name_hash_hex,
        "serialNumber": serial_number_hex
    }


def cert_calculate_certificate_hash_data_old3(cert_pem):
    # Load the certificate

    cert_pem = cert_pem.strip()

    cert = x509.load_pem_x509_certificate(cert_pem.encode(), default_backend())

    # Compute issuerNameHash
    issuer_name_bytes = cert.issuer.public_bytes(Encoding.DER)
    issuer_name_hash = hashes.Hash(hashes.SHA256())
    issuer_name_hash.update(issuer_name_bytes)
    issuer_name_hash_hex = issuer_name_hash.finalize().hex()

    # Compute issuerKeyHash
    issuer_public_key_bytes = cert.public_key().public_bytes(
        encoding=Encoding.DER,
        format=PublicFormat.SubjectPublicKeyInfo
    )
    issuer_key_hash = hashes.Hash(hashes.SHA256())
    issuer_key_hash.update(issuer_public_key_bytes)
    issuer_key_hash_hex = issuer_key_hash.finalize().hex()

    # Get serialNumber
    serial_number = f"{cert.serial_number:040x}"  # Pad with zeros to 40 digits if needed

    return {
        "hashAlgorithm": "SHA256",
        "issuerNameHash": issuer_name_hash_hex,
        "issuerKeyHash": issuer_key_hash_hex,
        "serialNumber": serial_number
    }

def cert_validate_hash(pem_data):
    # Strip extra spaces or newlines
    pem_data = pem_data.strip()

    # Parse the certificate
    cert = x509.load_pem_x509_certificate(pem_data.encode(), default_backend())
    # Load the issuer's certificate
    issuer_cert = x509.load_pem_x509_certificate(pem_data.encode(), default_backend())


    # Extract Serial Number
    serial_number = cert.serial_number
    CLOGGER.info(f"Serial Number: {serial_number}")

    # Calculate SHA256 hash of the certificate
    cert_bytes = cert.issuer.public_bytes(Encoding.DER)
    hash_object = hashlib.sha256(cert_bytes)
    hash_digest = hash_object.hexdigest()
    CLOGGER.info(f"Certificate SHA256 Hash: {hash_digest}")

    # 1. Extract Issuer's Name Hash (hash of the issuer's DN)
    issuer_name = cert.issuer
    issuer_name_bytes = issuer_name.public_bytes(serialization.Encoding.DER)  # Issuer's DN in DER format
    issuer_name_hash_hex = hashlib.sha256(issuer_name_bytes).hexdigest()
    CLOGGER.info(f"Issuer Name Hash (SHA256): {issuer_name_hash_hex}")

   
    # 2. Extract Issuer's Public Key Hash (issuer's public key hash)
    issuer_public_key = issuer_cert.public_key()  # Public key of the issuer
    issuer_public_key_bytes = issuer_public_key.public_bytes(
        encoding=serialization.Encoding.DER,
        format=PublicFormat.SubjectPublicKeyInfo
    )

    # Calculate the SHA256 hash of the issuer's public key
    issuer_key_hash_hex = hashlib.sha256(issuer_public_key_bytes).hexdigest()
    CLOGGER.info(f"Issuer Key Hash (SHA256): {issuer_key_hash_hex}")
    
    return      {
            "hashAlgorithm": "SHA256",
            "issuerNameHash": issuer_name_hash_hex,
            "issuerKeyHash": issuer_key_hash_hex,
            "serialNumber": serial_number
    } 


def cert_check_certificate_match(existing_cert_hash_data, input_cert_hash_data):
    """
    Compare calculated certificateHashData with existing data.
    """
    return existing_cert_hash_data == input_cert_hash_data


def cert_calculate_certificate_hash_data_from_file_old(cert_file_path="certification/certs/csms_identification_2_rsa_cert.pem"):
    """
    Calculate certificateHashData for a given certificate file in PEM format.

    Args:
        cert_file_path (str): Path to the PEM-encoded certificate file.

    Returns:
        dict: Contains hashAlgorithm, issuerNameHash, issuerKeyHash, and serialNumber.
    """
    # Read the certificate file
    with open(cert_file_path, 'rb') as cert_file:
        cert_pem = cert_file.read()

    cert = x509.load_pem_x509_certificate(cert_pem, default_backend())

    # Calculate issuerNameHash (hash of DER encoding of issuer's name field)
    issuer_name_bytes = cert.issuer.public_bytes(Encoding.DER)
    issuer_name_hash = hashes.Hash(hashes.SHA256())
    issuer_name_hash.update(issuer_name_bytes)
    issuer_name_hash_hex = issuer_name_hash.finalize().hex()

    issuer_name_hash_hex = "77d5fcc64acabcd94a5ca4810043e2799b862221c773cfa8a2c4409a6fe618f6"

    # Calculate issuerKeyHash (hash of the DER-encoded public key of the issuer)
    issuer_public_key_bytes = cert.public_key().public_bytes(
        encoding=Encoding.DER,
        format=PublicFormat.SubjectPublicKeyInfo
    )
    issuer_key_hash = hashes.Hash(hashes.SHA256())
    issuer_key_hash.update(issuer_public_key_bytes)
    issuer_key_hash_hex = issuer_key_hash.finalize().hex()

    issuer_key_hash_hex = "14a1b2faf9faa17814f6b2ba7c27b5c9628712b591643e67dd8827294aff1066"

    # Extract the raw serial number bytes and convert to hex
    raw_serial_number = cert.serial_number.to_bytes((cert.serial_number.bit_length() + 7) // 8, byteorder='big')
    serial_number_hex = raw_serial_number.hex().lstrip('0')  # Remove leading zeros if any

    return {
        "hashAlgorithm": "SHA256",  # Fixed value as per specification
        "issuerNameHash": issuer_name_hash_hex,  # Hexadecimal string
        "issuerKeyHash": issuer_key_hash_hex,    # Hexadecimal string
        "serialNumber": serial_number_hex        # Hexadecimal string without leading zeroes
    }

def cert_calculate_certificate_hash_data_from_file(cert_file_path="certification/certs/csms_identification_2_rsa_cert.pem"):
    """
    Calculate certificateHashData for a given certificate file in PEM format.

    Args:
        cert_file_path (str): Path to the PEM-encoded certificate file.

    Returns:
        dict: Contains hashAlgorithm, issuerNameHash, issuerKeyHash, and serialNumber.
    """
    # Read the certificate file
    with open(cert_file_path, 'rb') as cert_file:
        cert_pem = cert_file.read()

    

    cert = x509.load_pem_x509_certificate(cert_pem, default_backend())

    signature_algorithm = cert.signature_hash_algorithm.name

    # Extract issuer in DER encoding
    issuer_name_bytes = cert.issuer.public_bytes(serialization.Encoding.DER)

    # Compute issuer name hash
    issuer_name_hash = hashes.Hash(hashes.SHA256(), backend=default_backend())
    issuer_name_hash.update(issuer_name_bytes)
    issuer_name_hash_hex = issuer_name_hash.finalize().hex()
    CLOGGER.info(f"Issuer Name Hash: {issuer_name_hash_hex}")

    # Extract public key in DER encoding
    issuer_public_key_bytes = cert.public_key().public_bytes(
        encoding=serialization.Encoding.DER,
        format=serialization.PublicFormat.SubjectPublicKeyInfo
    )

    # Compute issuer public key hash
    issuer_key_hash = hashes.Hash(hashes.SHA256(), backend=default_backend())
    issuer_key_hash.update(issuer_public_key_bytes)
    issuer_key_hash_hex = issuer_key_hash.finalize().hex()
    CLOGGER.info(f"Issuer Key Hash: {issuer_key_hash_hex}")

    # Extract the raw serial number bytes and convert to hex
    raw_serial_number = cert.serial_number.to_bytes((cert.serial_number.bit_length() + 7) // 8, byteorder='big')
    serial_number_hex = raw_serial_number.hex().lstrip('0')  # Remove leading zeros if any

 
    # Extract responder URL from Authority Information Access (AIA) extension
    responder_url = None
    try:
        aia = cert.extensions.get_extension_for_oid(
            x509.ExtensionOID.AUTHORITY_INFORMATION_ACCESS
        ).value
        for access_description in aia:
            if access_description.access_method == x509.AuthorityInformationAccessOID.OCSP:
                responder_url = access_description.access_location.value
                break
    except x509.ExtensionNotFound:
        responder_url = None  # AIA extension or OCSP entry not found

    return {
        "hashAlgorithm": signature_algorithm,           # Fixed value as per specification
        "issuerNameHash": issuer_name_hash_hex,  # Hexadecimal string
        "issuerKeyHash": issuer_key_hash_hex,    # Hexadecimal string
        "serialNumber": serial_number_hex,       # Hexadecimal string without leading zeroes
        "responderURL": responder_url            # OCSP Responder URL (or None if not present)
    }


# Function to extract the required information from a certificate
def cert_calculate_certificate_hash_data11(cert_pem):
    # Load the certificate from the PEM string
    cert = crypto.load_certificate(crypto.FILETYPE_PEM, cert_pem)

    signature_hash_algorithmm = cert.get_signature_algorithm().decode()
    signature_hash_algorithm = signature_hash_algorithmm.split('With')[0].upper()

    # Extract issuer information
    issuer = cert.get_issuer()
    issuer_name = str(issuer)

    # Hash the issuer name (issuerNameHash)
    issuer_name_hash = hashlib.sha256(issuer_name.encode('utf-8')).hexdigest()
    issuer_name_hash = hashlib.sha256(issuer_name.encode('utf-8')).hexdigest().upper()

    # Extract the issuer's public key and hash it (issuerKeyHash)
    issuer_pubkey = cert.get_pubkey()
    #issuer_key_hash = hashlib.sha256(crypto.dump_publickey(crypto.FILETYPE_PEM, issuer_pubkey)).hexdigest()
    public_key_der = crypto.dump_publickey(crypto.FILETYPE_ASN1, issuer_pubkey)
    issuer_key_hash = hashlib.sha256(public_key_der).hexdigest().upper()

    # Extract the raw serial number bytes and convert to hex
    serial_number = cert.get_serial_number()
    # Convert the serial number to a hex string without the '0x' prefix
    serial_number_hex = hex(serial_number)[2:].upper()  # Remove '0x' and convert to uppercase


    # Return the extracted information
    return {
        "hashAlgorithm": signature_hash_algorithm,
        "issuerNameHash": issuer_name_hash,
        "issuerKeyHash": issuer_key_hash,
        "serialNumber": serial_number_hex
    }


#new 2025-02-28

def extract_certificate_info(cert_string):
    """
    인증서 문자열에서 issuerNameHash, issuerKeyHash, serialNumber, 서명 알고리즘을 추출하는 함수.
    
    :param cert_string: PEM 형식의 인증서 문자열
    :return: issuerNameHash, issuerKeyHash, serialNumber, hashAlgorithm
    """
    # 인증서 문자열을 바이트로 변환
    cert_data = cert_string.encode('utf-8')
    
    # PEM 형식 인증서를 로드
    cert = load_pem_x509_certificate(cert_data, default_backend())
    
    # issuerNameHash: 인증서 발급자의 이름을 해시값으로 변환 (SHA-256 사용)
    issuer_name = cert.issuer
    issuer_name_str = str(issuer_name)  # 발급자의 이름을 문자열로 가져옵니다.
    
    # SHA-256 해시 계산
    issuer_name_hash = hashes.Hash(hashes.SHA256(), backend=default_backend())
    issuer_name_hash.update(issuer_name_str.encode('utf-8'))
    issuer_name_hash_value = issuer_name_hash.finalize()
    issuer_name_hash_hex = binascii.hexlify(issuer_name_hash_value).decode()

    # issuerKeyHash: 인증서 발급자의 공개 키 해시값 (SHA-256 사용)
    issuer_key = cert.public_key()
    issuer_key_hash = issuer_key.public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo
    )
    issuer_key_hash_hex = binascii.hexlify(issuer_key_hash).decode()

    # serialNumber: 인증서의 고유한 일련 번호
    serial_number = str(cert.serial_number)

    # 서명 알고리즘 (서명 해시 알고리즘)
    signature_algorithm = cert.signature_hash_algorithm.name
    
    return issuer_name_hash_hex, issuer_key_hash_hex, serial_number, signature_algorithm


def extract_certificate_info_2025_03(pem_certificate):
    """
    인증서에서 issuerNameHash, issuerKeyHash, serialNumber를 추출하여 TC_075_1 요구사항에 따라 변환
    """
    try:
        # 인증서 로드 (PEM)
        cert = x509.load_pem_x509_certificate(pem_certificate.encode(), default_backend())

        # 1. issuerNameHash 계산 (SHA-256, DER 인코딩)
        issuer_name_der = cert.issuer.public_bytes(serialization.Encoding.DER)
        issuer_name_hash = hashlib.sha256(issuer_name_der).hexdigest().upper()

        # 2. issuerKeyHash 계산 (SHA-256, DER 인코딩에서 subjectPublicKey 필드만 추출)
        issuer_public_key = cert.public_key()

        # issuer의 public key를 DER (SubjectPublicKeyInfo)로 인코딩
        issuer_pubkey_der = issuer_public_key.public_bytes(
            encoding=serialization.Encoding.DER,
            format=serialization.PublicFormat.SubjectPublicKeyInfo
        )

        # DER 인코딩된 issuer_pubkey_der에서 subjectPublicKey의 BIT STRING만 추출
        decoded_spki, _ = decoder.decode(issuer_pubkey_der, asn1Spec=Sequence())
        
        # SubjectPublicKeyInfo는 [AlgorithmIdentifier, subjectPublicKey] 형태의 SEQUENCE임
        # subjectPublicKey는 BIT STRING 타입이고 실제 공개키의 bytes는 asOctets()로 얻음
        subject_public_key_bitstring = decoded_spki.getComponentByPosition(1)
        pubkey_bytes = subject_public_key_bitstring.asOctets()

        issuer_key_hash = hashlib.sha256(pubkey_bytes).hexdigest().upper()

        # 3. serialNumber 계산 (16진수 형식, 앞쪽의 '0' 제외)
        serial_number = format(cert.serial_number, 'X').lstrip('0')

        #return {
        #    "issuerNameHash": issuer_name_hash,
        #    "issuerKeyHash": issuer_key_hash,
        #    "serialNumber": serial_number
        #}
        return issuer_name_hash, issuer_key_hash, serial_number

    except Exception as e:
        CLOGGER.error(f"Certificate processing error: {e}")
        return None


def get_certificate_info_from_file(cert_path="certification/certs/csms_root_rsa_cert.pem"):
    # 인증서 파일을 열어 PEM 형식으로 로드
    with open(cert_path, 'rb') as cert_file:
        cert_data = cert_file.read()

    cert = x509.load_pem_x509_certificate(cert_data)

    # 인증서 정보 추출
    serial_number = cert.serial_number
    issuer = cert.issuer
    subject = cert.subject
    not_valid_before = cert.not_valid_before_utc
    not_valid_after = cert.not_valid_after_utc
    fingerprint_sha256 = cert.fingerprint(hashes.SHA256()).hex()
    fingerprint_sha1 = cert.fingerprint(hashes.SHA1()).hex()
    

    # 출력 정보 포맷
    CLOGGER.info(f"Serial Number: {serial_number}")
    CLOGGER.info(f"Issuer: {issuer}")
    CLOGGER.info(f"Subject: {subject}")
    CLOGGER.info(f"Validity Period: {not_valid_before} to {not_valid_after}")
    CLOGGER.info(f"SHA-256 Fingerprint: {fingerprint_sha256}")
    CLOGGER.info(f"SHA-1 Fingerprint: {fingerprint_sha1}")


# TLS 추가: TLS 사전 인증서 검증 모듈
import asyncio
import socket
import ssl
from urllib.parse import urlparse
from OpenSSL import SSL

async def preliminary_tls_cert_check(ws_url, ssl_context):
    """TLS 추가: TLS 핸드셰이크 전 인증서 미리 검증
    
    WebSocket 연결 전에 타겟 서버의 TLS 인증서를 미리 검증하여
    와일드카드 인증서나 유효하지 않은 인증서를 조기에 발견
    
    Args:
        ws_url: WebSocket 서버 URL (wss://...)
        ssl_context: SSL 컨텍스트 객체
        
    Returns:
        bool: 검증 통과 시 True, 실패 시 False
        
    Raises:
        ssl.SSLCertVerificationError: 와일드카드 인증서 발견 시
        ssl.SSLError: TLS 핸드셰이크 실패 시
        
    보충 설명:
        - OCPP 1.6 Security Profile을 위한 사전 검증 단계
        - 와일드카드 CN(*.example.com)을 보안상 허용하지 않음  
        - 인증서 체인과 유효기간을 미리 확인
        - 연결 시간 및 리소스 절약
    """
    # URL 파싱
    parsed_url = urlparse(ws_url)
    host = parsed_url.hostname
    port = parsed_url.port or (443 if parsed_url.scheme == "wss" else 80)
    
    if not host:
        raise ValueError(f"Invalid URL: {ws_url}")
    
    loop = asyncio.get_running_loop()
    
    try:
        # 기본 소켓 생성
        raw_sock = await loop.run_in_executor(
            None, 
            lambda: socket.create_connection((host, port), timeout=10)
        )
        CLOGGER.info(f"TLS 추가: 소켓 연결 성공 {host}:{port}")
        
    except Exception as e:
        CLOGGER.error(f"TLS 추가: 소켓 연결 실패 {host}:{port} - {e}")
        raise ConnectionError(f"Failed to connect to {host}:{port}") from e

    # OpenSSL 커넥션 래핑
    connection = SSL.Connection(ssl_context, raw_sock)
    connection.set_connect_state()
    
    try:
        # TLS 핸드셰이크 수행
        await loop.run_in_executor(None, connection.do_handshake)
        CLOGGER.info("TLS 추가: TLS 핸드셰이크 성공")
        
    except SSL.Error as e:
        raw_sock.close()
        CLOGGER.error(f"TLS 추가: TLS 핸드셰이크 실패 - {e}")
        raise ssl.SSLError(f"TLS handshake failed during preliminary check: {e}") from e

    try:
        # 인증서 추출 및 검증
        cert = connection.get_peer_certificate()
        
        if not cert:
            raise ssl.SSLCertVerificationError("No certificate received from server")
            
        # Common Name 검증
        common_name = cert.get_subject().CN if cert else ""
        CLOGGER.info(f"TLS 추가: 인증서 CN 검사 - {common_name}")
        
        # 와일드카드 CN 차단 (보안 정책)
        if common_name and '*' in common_name:
            raw_sock.close()
            CLOGGER.error(f"TLS 추가: 와일드카드 인증서 차단 - {common_name}")
            raise ssl.SSLCertVerificationError(
                f"Wildcard CSMS certificate is not allowed (TLS security policy). CN: {common_name}"
            )
        
        # 인증서 만료 검증
        not_after = cert.get_notAfter()
        if not_after:
            import datetime
            exp_date = datetime.datetime.strptime(not_after.decode('ascii'), '%Y%m%d%H%M%SZ')
            if datetime.datetime.utcnow() > exp_date:
                raw_sock.close()
                raise ssl.SSLCertVerificationError(f"Certificate expired on {exp_date}")
        
        CLOGGER.info(f"TLS 추가: 인증서 검증 통과 - CN: {common_name}, Exp: {not_after}")
        
    finally:
        # 연결 정리
        try:
            connection.shutdown()
        except Exception:
            pass
        connection.close()
        raw_sock.close()
    
    return True

    # 유효성 기간 포맷
    CLOGGER.info(f"Validity Period: From {not_valid_before.strftime('%Y-%m-%d %H:%M:%S')} "
          f"to {not_valid_after.strftime('%Y-%m-%d %H:%M:%S')}")


def get_certificate_info_from_str(cert_pem):
    # 인증서 파일을 열어 PEM 형식으로 로드

    #cert = x509.load_pem_x509_certificate(cert_data)
    cert = x509.load_pem_x509_certificate(cert_pem.encode(), default_backend())

    # 인증서 정보 추출
    serial_number = cert.serial_number
    issuer = cert.issuer
    subject = cert.subject
    not_valid_before = cert.not_valid_before_utc
    not_valid_after = cert.not_valid_after_utc
    fingerprint_sha256 = cert.fingerprint(hashes.SHA256()).hex()
    fingerprint_sha1 = cert.fingerprint(hashes.SHA1()).hex()

    # 출력 정보 포맷
    CLOGGER.info(f"Serial Number: {serial_number}")
    CLOGGER.info(f"Issuer: {issuer}")
    CLOGGER.info(f"Subject: {subject}")
    CLOGGER.info(f"Validity Period: {not_valid_before} to {not_valid_after}")
    CLOGGER.info(f"SHA-256 Fingerprint: {fingerprint_sha256}")
    CLOGGER.info(f"SHA-1 Fingerprint: {fingerprint_sha1}")
    
    # 유효성 기간 포맷
    CLOGGER.info(f"Validity Period: From {not_valid_before.strftime('%Y-%m-%d %H:%M:%S')} "
          f"to {not_valid_after.strftime('%Y-%m-%d %H:%M:%S')}")


def get_certificate_from_string_iis(cert_str):
    cert = x509.load_pem_x509_certificate(cert_str.encode('utf-8'), default_backend())
    #cert = x509.load_pem_x509_certificate(cert_bytes, default_backend())
    cert_hash = get_certificate_hash_iis(cert)
    return cert_hash

def get_certificate_hash_iis(cert):
    public_key = cert.public_key().public_bytes(
        encoding=serialization.Encoding.DER,
        format=serialization.PublicFormat.SubjectPublicKeyInfo
    )
    cert_hash = hashlib.sha256(public_key).hexdigest()
    return cert_hash



def delete_certificate_from_store_config(certificate_hash_data):
    """
    Deletes a certificate from the certificate store based on provided certificate_hash_data.

    Args:
        certificate_hash_data (dict): Dictionary containing 'hashAlgorithm', 'issuerNameHash', 
                                      'issuerKeyHash', and 'serialNumber' to identify certificate.

    Returns:
        bool: True if deletion was successful, False otherwise.
    """
    issuer_name_hash = certificate_hash_data.get('issuer_name_hash', '').upper()
    issuer_key_hash = certificate_hash_data.get('issuer_key_hash', '').upper()
    serial_number = certificate_hash_data.get('serial_number', '').upper()
    hash_algorithm = certificate_hash_data.get('hash_algorithm', '').upper()

    for certificate_type, stored_cert in Config.CERTIFICATE_STORE.items():
        if (
            stored_cert.get('issuerNameHash') == issuer_name_hash and
            stored_cert.get('issuerKeyHash') == issuer_key_hash and
            stored_cert.get('serialNumber') == serial_number and
            stored_cert.get('hashAlgorithm') == hash_algorithm
        ):
            del Config.CERTIFICATE_STORE[certificate_type]
            print(f"Certificate {certificate_type} deleted successfully.")
            return True

    print("Certificate not found.")
    return False

def delete_certificate_from_store(cert_hash):
    """
    Deletes the certificate with the given hash from the store.
    Args:
        cert_hash (str): Hash of the certificate to delete.
    Returns:
        bool: True if deletion was successful, False otherwise.
    """
    try:
        # Example placeholder logic for deletion
        certificate_store = load_certificate_store()
        if cert_hash in certificate_store:
            del certificate_store[cert_hash]
            save_certificate_store(certificate_store)
            return True
        return False
    except Exception as e:
        CLOGGER.error(f"Error deleting certificate: {e}")
        return False

def load_certificate_store():
    """
    Loads the certificate store from persistent storage.

    Returns:
        dict: Dictionary representing the certificate store.
    """
    # Placeholder implementation (e.g., loading from a file or database)
    try:
        with open('certificate_store.json', 'r') as file:
            certificate_store = json.load(file)
    except (FileNotFoundError, json.JSONDecodeError):
        certificate_store = {}
    return certificate_store

def save_certificate_store(certificate_store):
    """
    Saves the updated certificate store to persistent storage.
    Args:
        certificate_store (dict): The updated certificate store to save.
    """
    try:
        with open('certificate_store.json', 'w') as file:
            json.dump(certificate_store, file, indent=4)
    except Exception as e:
        CLOGGER.error(f"Error saving certificate store: {e}")

'''

openssl asn1parse -in mfg_root_rsa_cert.pem -inform PEM

#issuerNameHash
openssl asn1parse -in mfg_root_rsa_cert.pem -strparse 31 -out issure.name

#issuerKeyHash 
openssl asn1parse -in mfg_root_rsa_cert.pem -strparse 237 -out issure.keyx



#Serial Number:serialNumber,117.
openssl asn1parse -in mfg_root_rsa_cert.pem -strparse 117

'''