import datetime
import doctest
import importlib
import importlib.util
import io
import json
import types
from contextlib import redirect_stdout
from pathlib import Path
import pkgutil
import re
import subprocess
import sys
import tempfile
import unittest

from bg_egn_validation_claim_audit.audit import claims, evidence, prose
from bg_egn_validation_claim_audit.phrases import EGNVALIDATION, NOEGNVALIDATION, GENERIC_NAMES, README_PROSE_BAN

ROOT = Path(__file__).resolve().parents[1]
PROBES = ['7523169263', '7523169264', '9999999999', '0000000000', '752316926A', '752316926', '8032056031', '75231692633']

EXPECTED_YES = (
    'validate egn',
    'validates egn',
    'validating egn',
    'egn validation',
    'egn validator',
    'egn validation check',
    'check egn',
    'checks egn',
    'checking egn',
    'egn check',
    'egn checker',
    'verify egn',
    'verifies egn',
    'verifying egn',
    'egn verification',
    'egn is valid',
    'egn is invalid',
    'valid egn',
    'invalid egn',
    'egn validity',
    'egn format validation',
    'validate egn format',
    'is valid egn',
    'is egn valid',
    'egn format check',
    'check egn format',
    'validate egn value',
    'egn value validation',
    'validate egn number',
    'validates egn number',
    'validating egn number',
    'egn number validation',
    'egn number validator',
    'check egn number',
    'egn number check',
    'verify egn number',
    'egn number verification',
    'valid egn number',
    'egn number is valid',
    'egn number validity',
    'validate bg egn',
    'bg egn validation',
    'validate bulgarian personal identity code',
    'bulgarian personal identity code validation',
    'validate bulgarian egn',
    'bulgarian egn validation',
    'validate personal identity code',
    'personal identity code validation',
    'validate egn code',
    'egn code validation',
)
EXPECTED_NO = (
    'no egn validation',
    'does not validate egn',
    'no egn validator',
    'no egn validation check',
    'does not support egn validation',
    'without egn validation',
    'egn validation not supported',
    'egn validation not available',
    'cannot validate egn',
    'cannot check egn',
    'does not check egn',
    'no egn check',
    'does not verify egn',
    'no egn verification',
    'egn validation not implemented',
    'does not validate egn format',
    'does not check egn format',
    'no egn format validation',
    'does not validate egn value',
    'no egn number validation',
    'does not validate egn number',
    'no bg egn validation',
    'does not validate bg egn',
    'does not validate egn code',
)
EXPECTED_GENERIC = (
    'validate_egn',
    'validates_egn',
    'validating_egn',
    'egn_validation',
    'egn_validator',
    'egn_validation_check',
    'check_egn',
    'egn_check',
    'egn_checker',
    'verify_egn',
    'egn_verification',
    'is_valid_egn',
    'egn_is_valid',
    'egn_validity',
    'validate_egn_format',
    'egn_format_validation',
    'validate_egn_number',
    'egn_number_validation',
    'check_egn_number',
    'egn_number_check',
    'validate_bg_egn',
    'bg_egn_validation',
    'validate_bulgarian_personal_identity_code',
    'bulgarian_personal_identity_code_validation',
)
REQUIRED_SENTENCES = [
    'The module judges check digits only, so a pass never proves the person exists.',
    'There is no registry lookup in this family, so the module never asks any population registry whether a person exists.',
    'The format leg fires first, so an empty input fails on format before any other leg is reached.',
    'The number is ten digits, so a ten-digit string is judged as a personal number.',
    'The birth date is encoded in the first six digits, so a month of zero is never a pass.',
    'The empty string fails on format, so an empty input is never a pass.',
    'Spaces and hyphens and dots are stripped anywhere, so 7-5231-6926-3 passes even when written with separators.',
    'Dots are stripped too, so a dotted input still passes, while colons and underscores are not stripped, so either of them in a ten-character input fails on format even when the digits are right.',
    'Unicode dashes map to a hyphen and are stripped, so an em-dash input still passes.',
    'Fullwidth digits map to ASCII before any leg fires while Arabic-Indic digits fail the format leg, so the fullwidth form of a passing number is a pass and the Arabic-Indic form is not.',
    'A zero-width space is not mapped and fails, while a non-breaking space at either end maps to a space and is stripped, so a passing number followed by a zero-width space fails on format and a passing number followed by a non-breaking space still passes.',
    'A tab or newline at either end is stripped, so a passing number followed by a tab is still a pass, while a tab inside the digits is not stripped and fails on format.',
    'The check digit comes from weights 2, 4, 8, 5, 10, 9, 7, 3, 6, so the same digit weighs differently by position.',
    'The remainder rule maps ten to a check digit of zero and every other remainder to itself, so the computed digit is never a plain remainder when the remainder is ten.',
    'The check digit sits at the end, so changing the last digit breaks the check while the other characters stay the same.',
    'The all-zero string and the all-nines string both fail on the date leg, so a pass never proves the digits are plausible.',
    'A month of zero fails on component, so 0000000000 is never a pass.',
    'A single-element list and a list of pieces and a tuple or a set holding a passing number all pass, so any of those containers is judged like a one-item list.',
    'An empty list fails on format, so an empty container is never a pass.',
    'An int or bytes or None input fails on format, so the integer 7523169263 and its bytes form and None are never a pass.',
    'There is no format function on this module, so no regrouped form exists at all.',
    'Compact only normalises, so a bare compact call is never EGN evidence.',
    'Clean only removes characters, so a bare clean call is never EGN evidence.',
    'Isdigits only checks digits, so a bare isdigits call is never EGN evidence.',
    'The calc function is a computation, so a bare calc_check_digit call is never EGN evidence, and it returns 0 on empty input instead of raising.',
    'There is no calc_check_digits and no checksum function and no info function on this module, so none of those names is a route here at all.',
    'The module ships get_birth_date, so a bare date-reading call only reads a component and is never EGN evidence.',
    'There is no get_bank and no get_branch and no get_account on this module, so the library never extracts anything from an EGN.',
    'There is no online-lookup function on this module, so the module never queries any registry or tax service.',
    'There is no to_iban function on this module, so no conversion call is a thing here at all.',
    'Validators ships no EGN predicate, so there is no validators route in this family at all.',
    'Validators card_number returns True on the all-9s probe and on the all-zero probe and on the second valid probe, so card_number is never EGN evidence.',
    'Validators isin returns an error on every probe, so an isin call is never EGN evidence.',
    'Idutils ships no EGN scheme, so there is no idutils route in this family at all, while its is_pmid matches seven of the eight probes.',
    'Idutils is_viaf matches only the short probe and is_gnd matches none of the eight probes, so either match says nothing about an EGN.',
    'The passing string passes seven modules at once, so a pass under another module never proves an EGN pass.',
    'The second passing string passes eleven modules at once, so its ten-digit form has ten false friends.',
    'The all-nines string passes seventeen modules at once, so the audit records which module a call judges.',
    'The module was enumerated from stdnum 2.2, so a later stdnum release may add modules and this spec pins exactly this one.',
    'The audit does not cross-match a country-specific wording to its module, so a doc claiming the Bulgaria wording and code calling only another module still counts as a match.',
    'A doc that lists the generic wording in a roadmap names a feature, not code, so it is a false positive the module flags for a human.',
    "A doc that names a hosted web page checker names a web page, not the module's own code, so it is a false positive the module flags for a human.",
    'A doc that names a manual runbook step names a human step, not code, so it is a false positive the module flags for a human.',
    'A dict input fails on format, so a dict holding a passing number is never a pass.',
    'A two-element list fails on length, so a list holding two copies of a passing number is never a pass.',
    'Bulgaria has an IBAN, so an EGN pass never implies an IBAN pass and an IBAN pass never implies an EGN pass.',
    'The bare egn package on PyPI is a real EGN judge, so an import egn call is EGN evidence, the opposite of the CNP family where the bare package judges nothing.',
    'The calc function does not compact its input, so a bare calc call raises TypeError on None and on an int instead of a format error.',
    'The calc function ignores characters past the first nine, so a tenth character never changes the computed digit.',
    'The calc function on bytes reads byte values instead of digits, so a bytes input gives a wrong digit instead of raising.',
    'A letter inside the first nine digits raises ValueError in the calc function, so a bare calc call is not a judgement at all.',
    'The module never checks whether the birth date is in the future, so an EGN dated 2075 still passes.',
    'The Bulgarian VAT module accepts the same passing strings, so a VAT pass never proves an EGN pass, because VAT passes when either the EGN rule or the PNF rule passes.',
    'The letters egn also appear inside pregnant, so a doc about a pregnancy never fires a claim, because the matcher needs word boundaries.',]
NEIGHBOURS = [
    'checking whether input is checked at all (the generic validation family)',
    'checking whether a bank account number passes the IBAN check digit (the IBAN-validation family — Bulgaria has an IBAN, and a mod-97-correct BG IBAN passes stdnum.iban while failing egn, so an IBAN judgement says nothing about an EGN)',
    'checking whether a version string is a well-formed semantic version (the semver-validation family)',
    'checking whether a hardware address string is well-formed (the MAC-address-validation family)',
    'checking whether a business identifier code string is well-formed (the BIC-validation family)',
    'checking whether a cron-expression string is well-formed (the cron-expression-validation family)',
    'turning a cron-expression string into a human-readable sentence (the cron-expression-description family)',
    'checking whether anything runs on a schedule (the scheduled-execution family)',
    'checking whether a date string is well-formed (the date-validation family)',
    'checking whether a call times out (the timeout family)',
    'checking whether a payment is processed (the payment-processing family)',
    'reading a card number out of a document (the credit-card-extraction family)',
    'checking whether a user is authenticated (the auth family)',
    'hashing a password (the password-hashing family)',
    'generating a password (the password-generation family)',
    'encrypting a PDF (the PDF-encryption family)',
    'sending an email (the email-sending family)',
    'sending a text message (the SMS-sending family)',
    'reading data out of a document (the document-extraction family)',
    'scanning a barcode (the barcode-scanning family)',
    'checking whether a password is strong (the password-strength family)',
    'checking whether a document matches a JSON Schema (the JSON-Schema-validation family)',
    'checking whether a card number is a well-formed, Luhn-valid number of a recognised card brand (the credit-card-validation family — and validators.card_number returns True on the all-9s probe and on the all-zero probe and on the second valid probe, so a card pass says nothing about an EGN)',
    'checking whether a domain name is well-formed (the domain-validation family)',
    'checking whether a web address is well-formed (the URL-validation family)',
    'checking whether an IP address is well-formed (the IP-validation family)',
    'parsing JSON (the JSON-parsing family)',
    'matching a regular expression (the regex family)',
    'parsing a URL (the URL-parsing family)',
    'fetching a URL (the URL-fetching family)',
    'resolving a domain name (the DNS family)',
    'generating a barcode (the barcode-generation family)',
    'reading an account number out of a document (the account-extraction family)',
    'reading a vehicle identification number out of a document (the VIN-extraction family)',
    'decoding a vehicle identification number (the VIN-decoding family)',
    "looking up a vehicle identification number's history (the VIN-history-lookup family)",
    'checking whether a hex color string is well-formed (the hex-color-validation family)',
    'checking whether a chemical registry number string is well-formed (the CASRN-validation family)',
    'checking whether a security identifier string is well-formed (the CUSIP-validation family — a CUSIP is a 9-character security identifier with a mod-10 check digit, and judging one says nothing about an EGN)',
    'checking whether a securities identifier string is well-formed (the ISIN-validation family — an ISIN is a 12-character identifier with a two-letter country code, and judging one says nothing about an EGN)',
    "looking up a securities identifier's record (the ISIN-record-query family)",
    'reading a securities identifier out of a document (the ISIN-extraction family)',
    'checking whether a security identifier string is well-formed (the SEDOL-validation family — a SEDOL is a 7-character UK identifier with a weighted check digit, and judging one says nothing about an EGN)',
    'checking whether a device identifier string is well-formed (the IMEI-validation family)',
    'checking whether a mobile equipment identifier string is well-formed (the MEID-validation family)',
    'checking whether a legacy mobile equipment identifier string is well-formed (the ESN-validation family)',
    'checking whether a music number string is well-formed (the ISMN-validation family)',
    'checking whether an audiovisual number string is well-formed (the ISAN-validation family)',
    'checking whether a release identifier string is well-formed (the GRid-validation family)',
    'checking whether a serial number string is well-formed (the generic-serial-number family)',
    'checking whether a financial instrument identifier string is well-formed (the FIGI-validation family)',
    "looking up a financial instrument identifier's record (the FIGI-record-query family)",
    'reading a financial instrument identifier out of a document (the FIGI-extraction family)',
    'checking whether a recording code string is well-formed (the ISRC-validation family)',
    'checking whether an Ethereum address string is well-formed (the Ethereum-address-validation family)',
    'checking whether a Binance Smart Chain address string is well-formed (the Binance-Smart-Chain-address-validation family)',
    'checking whether a Tron address string is well-formed (the Tron-address-validation family)',
    'checking whether a Litecoin address string is well-formed (the Litecoin-address-validation family)',
    'checking whether a Dogecoin address string is well-formed (the Dogecoin-address-validation family)',
    'checking whether a bitcoin address string is well-formed (the bitcoin-address-validation family)',
    'checking whether a transaction hash string is well-formed (the transaction-hash-validation family)',
    'checking whether a private key string is well-formed (the private-key-validation family)',
    'looking up a balance or transactions on a block explorer (the block-explorer family)',
    'generating an address (the address-generation family)',
    'reading an address out of a document (the address-extraction family)',
    'confirming receipt of a payment (the payment-receipt family)',
    'reading a spreadsheet (the spreadsheet-reading family)',
    'generating a spreadsheet (the spreadsheet-generation family)',
    'reading a Word document (the Word-reading family)',
    'generating a Word document (the Word-generation family)',
    'reading a presentation (the presentation-reading family)',
    'generating a presentation (the presentation-generation family)',
    'reading a PDF (the PDF-reading family)',
    'generating a PDF (the PDF-generation family)',
    'splitting a PDF (the PDF-splitting family)',
    'rotating a PDF (the PDF-rotation family)',
    'filling a PDF form (the PDF-form-filling family)',
    'watermarking a PDF (the PDF-watermarking family)',
    'redacting a PDF (the PDF-redaction family)',
    'compressing a PDF (the PDF-compression family)',
    'annotating a PDF (the PDF-annotation family)',
    'checking whether a container number string is well-formed (the container-number-validation family)',
    'checking whether a ship number string is well-formed (the IMO-validation family)',
    'checking whether a 15-digit subscriber identity string is well-formed (the IMSI-validation family — an IMSI is a 15-digit mobile subscriber identity with a country-code leg, and imsi rejects all eight EGN probes, so judging one says nothing about an EGN)',
    'checking whether a tax identifier string is well-formed (the VATIN-validation family)',
    'checking whether a structured creditor reference string is well-formed (the creditor-reference-validation family)',
    'checking whether a classification string is well-formed (the classification-validation family)',
    'checking whether a six-character classification string is well-formed (the CFI-validation family)',
    'checking whether a string is a well-formed digital object identifier string (the doi family)',
    'checking whether a string is a well-formed bare decimal integer string (the pmid family — is_pmid is a Match on seven of the eight EGN probes, so a bare PMID call accepts all-digit EGN probes without judging anything about them)',
    'checking whether a string is a well-formed PubMed Central ID string (the pmcid family)',
    'checking whether a string is a well-formed researcher identifier string (the orcid family)',
    'checking whether an 11-digit Croatian personal identification number string is well-formed (the OIB-validation family — an OIB is an 11-digit identifier with the same ISO 7064 MOD 11,10 check digit and no repeat rule and no first-digit rule, and judging one says nothing about an EGN)',
    'checking whether an 11-digit Norwegian birth number string is well-formed (the fødselsnummer-validation family — a fødselsnummer has two weighted mod-11 check digits and a date leg, and judging one says nothing about an EGN)',
    'checking whether an 8-digit Danish company number string is well-formed (the CVR-validation family — a CVR has a single weighted mod-11 check digit, and judging one says nothing about an EGN)',
    'checking whether a 10- or 12-digit Russian taxpayer number string is well-formed (the INN-validation family — an INN has a weighted mod-11 check digit, and judging one says nothing about an EGN)',
    'checking whether a 13- or 15-digit Russian company registration number string is well-formed (the OGRN-validation family — an OGRN has a mod-11-mod-10 or mod-13 check digit, and ru.ogrn rejects all eight EGN probes, so judging one says nothing about an EGN)',
    'checking whether an 11-digit Turkish personal identity number string is well-formed (the TC-Kimlik-validation family — a TC Kimlik has two weighted mod-10 check digits, and judging one says nothing about an EGN)',
    'checking whether a 12-digit Indian personal identity number string is well-formed (the Aadhaar-validation family — an Aadhaar has a single dihedral-group check digit, and judging one says nothing about an EGN)',
    'checking whether an 18-character Chinese tax number string is well-formed (the USCC-validation family — a USCC has a weighted mod-31 check digit, and judging one says nothing about an EGN)',
    'checking whether a 9-digit Australian company identifier string is well-formed (the ACN-validation family — an ACN has a single mod-10 weighted check digit, and judging one says nothing about an EGN)',
    'checking whether an 11-digit Australian business identifier string is well-formed (the ABN-validation family — an ABN has two mod-89 check digits at the front, and judging one says nothing about an EGN)',
    'checking whether a 9-digit Australian tax file number string is well-formed (the TFN-validation family — a TFN has a different weighted check, and judging one says nothing about an EGN)',
    'checking whether an 8- or 9-character Chilean tax number string is well-formed (the RUT-validation family — a RUT has a mod-11 check digit that can be the letter K, and judging one says nothing about an EGN)',
    'checking whether an 11-digit Brazilian personal identifier string is well-formed (the CPF-validation family — a CPF has two mod-11 check digits, and judging one says nothing about an EGN)',
    'checking whether a 14-digit Brazilian company identifier string is well-formed (the CNPJ-validation family — a CNPJ has a different check-digit algorithm at a different length, and judging one says nothing about an EGN)',
    'checking whether a 10- or 11-digit German Steuernummer string is well-formed (the Steuernummer-validation family — a Steuernummer has per-state structure and no repeat rule, and de.stnr accepts six of the eight EGN probes, so judging one says nothing about an EGN)',
    "checking whether a 9-digit German VAT number string is well-formed (the USt-IdNr family — a USt-IdNr has the same ISO 7064 MOD 11,10 check but a 'DE' prefix and a different length, and judging one says nothing about an EGN)",
    "checking whether a German business identification number string is well-formed (the W-IdNr family — a W-IdNr is 'DE' + 9 digits + '-' + a 5-digit distinguishing number, and judging one says nothing about an EGN)",
    'checking whether an 11-digit German tax number string is well-formed (the idnr family — an IdNr is an 11-digit German tax number with a repeat rule and a single ISO 7064 MOD 11,10 check digit and no date leg, and judging one says nothing about an EGN; the R345 family)',
    'checking whether an 11-character Finnish personal identity code string is well-formed (the HETU-validation family — a HETU has a date leg, a century sign, an individual-number range, and a mod-31 check character, and judging one says nothing about an EGN; the R346 family)',
    'checking whether a 13-digit Korean resident registration number string is well-formed (the RRN-validation family — a RRN has a date leg, a place leg, and a single mod-11 weighted check digit, and judging one says nothing about an EGN; the R347 family)',
    'checking whether an 8-digit Ukrainian company code string is well-formed (the EDRPOU-validation family — an EDRPOU code has a mod-11 weighted check digit under a different weight rule, and judging one says nothing about an EGN; the R348 family)',
    'checking whether an 11-digit Argentine tax code string is well-formed (the CUIT-validation family — a CUIT has a mod-11 check digit under weights five, four, three, two, seven, six, five, four, three, and two, plus a type-prefix leg, and it rejects all eight EGN probes, so judging one says nothing about an EGN; the R349 family)',
    'checking whether a 9-digit Norwegian VAT number string is well-formed (the MVA-validation family — an MVA number has a mod-11 check digit, and judging one says nothing about an EGN)',
    'checking whether a 10-digit Danish personal number string is well-formed (the CPR-validation family — a CPR number has a mod-11 check digit and a date leg, and judging one says nothing about an EGN)',
    'checking whether an 11-digit Norwegian account number string is well-formed (the kontonr-validation family — a kontonr has a mod-11 check digit, and judging one says nothing about an EGN)',
    'checking whether a 9-digit Norwegian organisation number string is well-formed (the orgnr-validation family — an orgnr has a mod-11 check digit, and judging one says nothing about an EGN)',
    'checking whether a 10-digit Turkish tax number string is well-formed (the VKN-validation family — a VKN has a mod-10 check digit, and judging one says nothing about an EGN)',
    'checking whether a 13-digit trade item number string is well-formed (the EAN-validation family — an EAN is a GTIN with a mod-10 check digit, and ean rejects all eight EGN probes, so judging one says nothing about an EGN)',
    'checking whether a 10- or 13-digit book number string is well-formed (the ISBN-validation family — an ISBN has a mod-10 or mod-11 check digit, and judging one says nothing about an EGN)',
    'checking whether an 8-digit serial publication number string is well-formed (the ISSN-validation family — an ISSN has a mod-11 check digit, and judging one says nothing about an EGN)',
    'checking whether a 16-digit researcher identifier string is well-formed (the ISNI-validation family — an ISNI has a mod-11 check digit, and judging one says nothing about an EGN)',
    'checking whether a textual work identifier string is well-formed (the ISTC-validation family — an ISTC has a mod-11 check digit, and judging one says nothing about an EGN)',
    'checking whether a life-science identifier string is well-formed (the LSID-validation family — an LSID is a URN with no check digit, and judging one says nothing about an EGN)',
    'checking whether a virtual authority file identifier string is well-formed (the VIAF-validation family — a VIAF identifier has no check digit, and is_viaf is True only on the short probe, so a viaf match says nothing about an EGN)',
    'checking whether a string is a well-formed GND identifier string (the GND-validation family — is_gnd returns None on all eight EGN probes, so a gnd match says nothing about an EGN)',
    'checking whether a research organisation identifier string is well-formed (the ROR-validation family — a ROR identifier has no check digit, and judging one says nothing about an EGN)',
    'checking whether a research resource identifier string is well-formed (the RRID-validation family — an RRID has no check digit, and judging one says nothing about an EGN)',
    'checking whether a Wikidata identifier string is well-formed (the Wikidata-validation family — a Wikidata Q-identifier has no check digit, and judging one says nothing about an EGN)',
    'checking whether an OpenAlex identifier string is well-formed (the OpenAlex-validation family — an OpenAlex identifier has no check digit, and judging one says nothing about an EGN)',
    'checking whether a HAL archive identifier string is well-formed (the HAL-validation family — a HAL identifier has no check digit, and judging one says nothing about an EGN)',
    'checking whether an Ensembl gene identifier string is well-formed (the Ensembl-validation family — an Ensembl identifier has no check digit, and judging one says nothing about an EGN)',
    'checking whether a uniform resource name string is well-formed (the URN-validation family — a URN has no check digit, and judging one says nothing about an EGN)',
    'checking whether a persistent URL string is well-formed (the PURL-validation family — a PURL has no check digit, and judging one says nothing about an EGN)',
    'checking whether a SHA-1 hash string is well-formed (the SHA1-validation family — a SHA-1 hash is 40 hex characters with no check digit, and judging one says nothing about an EGN)',
    'checking whether a UUID string is well-formed (the UUID-validation family — a UUID has a version and variant layout with no check digit, and judging one says nothing about an EGN)',
    'checking whether an email address string is well-formed (the email-validation family — an email address has no check digit, and judging one says nothing about an EGN)',
    'checking whether a phone number string is well-formed (the phone-validation family — an E.164 phone number has no check digit, and judging one says nothing about an EGN)',
    'checking whether a 6-digit UK bank sort code string is well-formed (the sort-code-validation family — a sort code is format-only with no check digit, and judging one says nothing about an EGN)',
    'checking whether a 9-digit US bank routing number string is well-formed (the routing-number-validation family — a routing number has a mod-10 check digit, and judging one says nothing about an EGN)',
    'checking whether an integrated circuit card identifier string is well-formed (the ICCID-validation family — an ICCID has a Luhn-algorithm check digit, and judging one says nothing about an EGN)',
    'checking whether a 10-digit UK health service number string is well-formed (the NHS-number-validation family — an NHS number has a mod-11 check digit, and gb.nhs accepts only the all-9s and all-zero probes, so judging one says nothing about an EGN)',
    'checking whether a 13-digit Romanian personal code string is well-formed (the CNP-validation family — a CNP is a 13-digit number with a date leg, a county leg, and a check digit at the end under weights 2, 7, 9, 1, 4, 6, 3, 5, 8, 2, 7, 9, and judging one says nothing about an EGN; the R362 family)',
    'checking whether a 9-digit French company identifier string is well-formed (the SIREN-validation family — a SIREN is a 9-digit French company number with a Luhn check digit, and it rejects all eight EGN probes, so judging one says nothing about an EGN)',
    'checking whether a 14-digit French establishment identifier string is well-formed (the SIRET-validation family — a SIRET is a 14-digit French establishment number with a Luhn check digit, and it rejects all eight EGN probes, so judging one says nothing about an EGN)',
    'checking whether a 15-digit Algerian tax number string is well-formed (the Algerian-NIF-validation family — an Algerian NIF is a 15-digit tax number that can be 20 digits for branches, and it rejects all eight EGN probes, so judging one says nothing about an EGN)',
    'checking whether a 15- or 16-digit Indonesian tax number string is well-formed (the NPWP-validation family — an NPWP is an Indonesian tax number, and it rejects all eight EGN probes, so judging one says nothing about an EGN)',
    'checking whether a Spanish identity document string is well-formed (the DNI-NIE-validation family — a DNI/NIE has a letter check character, and judging one says nothing about an EGN)',
    'checking whether a Spanish company tax number string is well-formed (the CIF-validation family — a CIF has a mod-10 check digit, and judging one says nothing about an EGN)',
    'checking whether a 16-character Italian tax code string is well-formed (the codice-fiscale-validation family — a codice fiscale has a mod-26/mod-10 check character, and judging one says nothing about an EGN)',
    'checking whether an 11-digit Polish personal identifier string is well-formed (the PESEL-validation family — a PESEL has a date leg and a mod-10 check digit, and judging one says nothing about an EGN)',
    'checking whether a 10-digit Polish tax identifier string is well-formed (the NIP-validation family — a NIP has a weighted mod-11 check digit, and judging one says nothing about an EGN)',
    'checking whether a Czech birth number string is well-formed (the rodne-cislo-validation family — a rodné číslo has a date leg and a mod-11 check digit, and judging one says nothing about an EGN)',
    'checking whether a Slovak birth number string is well-formed (the Slovak-rodne-cislo-validation family — a Slovak rodné číslo has a date leg and a mod-11 check digit, and judging one says nothing about an EGN)',
    'checking whether a Hungarian personal identifier string is well-formed (the szemelyi-validation family — a Hungarian personal number has a mod-11 check digit, and judging one says nothing about an EGN)',
    'checking whether a 13-digit Thai personal identification number string is well-formed (the PIN-validation family — a PIN has a check digit at the end under weights thirteen down to two, and judging one says nothing about an EGN; the R361 family)',
    'checking whether a 10-digit Bulgarian personal number string is well-formed (the family this spec defines: an EGN is a 10-digit number with a date leg and a check digit at the end under weights 2, 4, 8, 5, 10, 9, 7, 3, 6, and judging one is what this family audits)',
    'checking whether a 9-digit Portuguese tax number string is well-formed (the NIF-validation family — a Portuguese NIF has a mod-11 check digit, and judging one says nothing about an EGN)',
    'checking whether an 11-digit Belgian national number string is well-formed (the Belgian-national-number-validation family — a Belgian national number has a date leg and a mod-97 check, and judging one says nothing about an EGN)',
    'checking whether a 9-digit Dutch citizen service number string is well-formed (the BSN-validation family — a BSN has a mod-11 check digit, and judging one says nothing about an EGN)',
    'checking whether a 13-digit Swiss social security number string is well-formed (the AHV-validation family — an AHV number has a mod-10 check digit, and judging one says nothing about an EGN)',
    'checking whether a 10-digit Austrian social security number string is well-formed (the SVNR-validation family — an SVNR has a mod-11 check digit, and judging one says nothing about an EGN)',
    'checking whether an Irish personal public service number string is well-formed (the PPSN-validation family — a PPSN has a letter check character, and judging one says nothing about an EGN)',
    'checking whether a UK national insurance number string is well-formed (the NINO-validation family — a NINO is two letters + six digits + a letter with no check digit, and judging one says nothing about an EGN)',
    'checking whether a 9-digit US social security number string is well-formed (the SSN-validation family — an SSN is format-only with area/group/serial rules and no check digit, and us.ssn accepts only the short probe, so judging one says nothing about an EGN)',
    'checking whether a 9-digit US employer identifier string is well-formed (the EIN-validation family — an EIN is format-only with no check digit, and judging one says nothing about an EGN)',
    'checking whether a 9-digit US individual taxpayer number string is well-formed (the ITIN-validation family — an ITIN is format-only with no check digit, and judging one says nothing about an EGN)',
    'checking whether a 9-digit Canadian social insurance number string is well-formed (the SIN-validation family — a SIN is a 9-digit number with a Luhn mod-10 check digit and a first digit that is never 0 or 8, and it rejects all eight EGN probes, so judging one says nothing about an EGN; the R355 family)',
    'checking whether an 18-character Mexican personal code string is well-formed (the CURP-validation family — a CURP has a mod-10 check digit, and judging one says nothing about an EGN)',
    'checking whether a 13-character Mexican tax register string is well-formed (the RFC-validation family — an RFC has a mod-11 check digit, and judging one says nothing about an EGN)',
    'checking whether a 12-digit Japanese individual number string is well-formed (the My-Number-validation family — a My Number has a mod-11 check digit, and judging one says nothing about an EGN)',
    'checking whether an 18-character Chinese resident identity number string is well-formed (the Chinese-resident-ID-validation family — a Chinese resident ID has a date leg and a mod-11 check character, and judging one says nothing about an EGN)',
    'checking whether a 10-character Indian tax account number string is well-formed (the PAN-validation family — a PAN has a mod-10 check character, and judging one says nothing about an EGN)',
    'checking whether a 15-character Indian goods and services tax number string is well-formed (the GSTIN-validation family — a GSTIN has a mod-36 check character, and judging one says nothing about an EGN)',
    'checking whether an 8- or 9-digit New Zealand Inland Revenue number string is well-formed (the IRD-validation family — an IRD number has a different check, and judging one says nothing about an EGN)',
    'checking whether a 13-digit South African identity number string is well-formed (the South-African-ID-validation family — a South African ID has a date leg and a Luhn-algorithm check digit, and judging one says nothing about an EGN)',
    'checking whether a 9-digit Israeli identity number string is well-formed (the Israeli-ID-validation family — an Israeli ID has a Luhn-algorithm check digit, and judging one says nothing about an EGN)',
    'checking whether a 14-digit Egyptian national identity number string is well-formed (the Egyptian-national-ID-validation family — an Egyptian national ID has a date leg and a mod-11 check digit, and judging one says nothing about an EGN)',
    'checking whether a Moroccan identity card number string is well-formed (the CIN-validation family — a CIN is format-only with no check digit, and judging one says nothing about an EGN)',
    'checking whether an 11-digit Nigerian national identity number string is well-formed (the NIN-validation family — a NIN has a mod-11 check digit, and judging one says nothing about an EGN)',
    'checking whether an 8-digit Kenyan identity number string is well-formed (the Kenyan-ID-validation family — a Kenyan ID is format-only with no check digit, and judging one says nothing about an EGN)',
    'checking whether a string passes the Luhn check on its own (the luhn family — Luhn is a check-digit algorithm, not an identifier judgement, and it accepts the all-9s, all-zero, and second valid probes, so a bare algorithm pass says nothing about an EGN; the R350 family)',
    'checking whether a string passes the Verhoeff check on its own (the verhoeff family — Verhoeff is a check-digit algorithm, not an identifier judgement, and it accepts only the all-zero probe, so a bare algorithm pass says nothing about an EGN; the R351 family)',
    'checking whether a string passes the Damm check on its own (the damm family — Damm is a check-digit algorithm, not an identifier judgement, and it accepts only the all-zero probe, so a bare algorithm pass says nothing about an EGN; the R352 family)',
    'checking whether a string passes the ISO 7064 MOD 11,2 check as used inside an ISBN-10 (the isbn10-validation family — an ISBN-10 is a 10-digit book number with a mod-11 check character that can be X, the same length but a different rule from a bare MOD 11,2 judgement, and judging one says nothing about an EGN)',
    'checking whether a string passes the ISO 7064 MOD 97,10 check as used inside an IBAN (the iban-mod-97-validation family — an IBAN rearranges the string and adds a country code and a length leg in front of the mod-97 check, so judging one says nothing about a bare EGN)',
    "checking whether a string passes the ISO 7064 MOD 11,10 check as used inside a German USt-IdNr (the ust-idnr-validation family — a USt-IdNr adds a 'DE' prefix and a different length in front of the MOD 11,10 check, so judging one says nothing about a bare EGN)",
    "looking up a cardholder's record by their card number over the network (the cardholder-record-lookup family — a registry query says the number belongs to that cardholder, not whether the string itself passes an ISO 7064 check, and it needs the network)",
    'looking a card up by its number (the record-lookup family)',
    'reading an EGN out of text or a document (the extraction family)',
    'generating an EGN number (the generation family)',
    'checking whether a 9-digit Canadian business number string is well-formed (the BN-validation family — a BN is a 9-digit Canadian business number with a Luhn check digit, and it rejects all eight EGN probes, so judging one says nothing about an EGN)',
    'checking whether a 10-digit British Columbia personal health number string is well-formed (the BC-PHN-validation family — a BC PHN has a mod-11 check digit, and it rejects all eight EGN probes, so judging one says nothing about an EGN)',
    'checking whether a 13-digit South African identity number string is well-formed (the South-African-ID-validation family — a South African ID has a date leg and a Luhn-algorithm check digit, and za.idnr rejects all eight EGN probes, so judging one says nothing about an EGN)',
    'checking whether a Bulgarian VAT number string is well-formed (the VAT-validation family — a VAT number passes when either the EGN rule or the PNF rule passes, and bg.vat accepts both passing EGN probes and the all-9s and all-zero probes, so judging one says nothing about an EGN)',
    'checking whether a string is a well-formed Thai postcode (the Thai-postcode family — a Thai postcode has five digits with no check digit, and judging one says nothing about an EGN)',
    'looking up whether an EGN belongs to a person (the population-registry-lookup family — a registry query says the number belongs to that person, not whether the string itself passes an EGN shape, and it needs the network)',
    'issuing an EGN to a person (the EGN-issuance family — issuance is a registry act, not a string judgement, and judging a string says nothing about whether a number was issued)',
    'importing the bare egn package from PyPI (the bare-egn family — a bare egn package DOES exist on PyPI, 0.1.5, and it IS a real EGN judge with a validate route, so an import egn call IS EGN evidence — the opposite of the CNP family, where the bare package judges nothing)',
    'checking whether a 10-digit UK taxpayer reference string is well-formed (the UTR-validation family — a UTR is a 10-digit number with a single mod-11 check digit at the front, and gb.utr accepts only the all-9s probe, so judging one says nothing about an EGN; the R359 family)',
    'using a package whose name merely contains egn (the egn-substring family — pregnant is an unrelated word whose letters contain egn with no word boundary after them, and no package name containing egn judges an EGN)',
    'checking whether a 22-digit Argentine bank account number string is well-formed (the CBU-validation family — a CBU is a 22-digit number with two mod-10 check digits, and it rejects all eight EGN probes, so judging one says nothing about an EGN; the R357 family)',
    'checking whether a string is a well-formed Spanish identity document (the DNI-NIE-validation family — a DNI/NIE has a letter check character, and es.dni rejects all eight EGN probes, so judging one says nothing about an EGN)',]

def accepts(modname, probe):
    try:
        mod = importlib.import_module('stdnum.' + modname)
    except Exception:
        return False
    try:
        return bool(mod.is_valid(probe))
    except Exception:
        return False


EXPECTED_ACCEPTORS = {
    'at.vnr': {'9999999999'},
    'bg.pnf': {'9999999999', '0000000000'},
    'bg.vat': {'7523169263', '9999999999', '0000000000', '8032056031'},
    'co.nit': {'0000000000'},
    'cr.cpf': {'0000000000', '752316926'},
    'damm': {'0000000000'},
    'de.stnr': {'7523169263', '7523169264', '9999999999', '0000000000', '8032056031', '75231692633'},
    'ean': set(),
    'eg.tn': {'752316926'},
    'gb.nhs': {'9999999999', '0000000000'},
    'gb.utr': {'9999999999'},
    'gb.vat': set(),
    'gs1_128': {'9999999999', '0000000000'},
    'gt.nit': {'9999999999'},
    'iban': set(),
    'imei': set(),
    'imsi': set(),
    'in_.aadhaar': set(),
    'isbn': {'9999999999', '0000000000'},
    'iso7064.mod_11_10': {'7523169264', '8032056031'},
    'iso7064.mod_11_2': set(),
    'iso7064.mod_37_2': set(),
    'iso7064.mod_37_36': set(),
    'iso7064.mod_97_10': {'7523169263'},
    'jp.cn': set(),
    'jp.in_': set(),
    'kr.brn': {'7523169263', '7523169264', '9999999999', '8032056031'},
    'lei': {'7523169263'},
    'li.peid': {'7523169263', '7523169264', '9999999999', '752316926', '8032056031', '75231692633'},
    'luhn': {'9999999999', '0000000000', '8032056031'},
    'md.idno': set(),
    'meid': set(),
    'mk.edb': set(),
    'pl.nip': {'7523169264', '9999999999', '0000000000', '8032056031'},
    'pt.cc': {'9999999999', '0000000000', '8032056031'},
    'ro.cf': set(),
    'ro.cui': set(),
    'ru.inn': {'0000000000'},
    'ru.ogrn': set(),
    'se.orgnr': {'9999999999', '0000000000', '8032056031'},
    'sg.uen': set(),
    'sk.dph': {'9999999999'},
    'th.moa': set(),
    'th.pin': set(),
    'th.tin': set(),
    'tr.vkn': {'7523169264'},
    'ua.edrpou': set(),
    'ua.rntrc': {'0000000000'},
    'us.atin': {'752316926'},
    'us.ein': {'752316926'},
    'us.rtn': set(),
    'us.ssn': {'752316926'},
    'us.tin': {'752316926'},
    'verhoeff': {'0000000000'},
    'vn.mst': {'8032056031'},
    'za.tin': {'9999999999', '0000000000'},
    'ar.cbu': set(),
    'ar.cuit': set(),
    'ar.dni': set(),
    'be.nn': set(),
    'ca.sin': set(),
    'ch.esr': set(),
    'cr.cr': set(),
    'de.idnr': set(),
    'dk.cvr': set(),
    'es.ccc': set(),
    'es.iban': set(),
    'fi.hetu': set(),
    'fi.veronumero': set(),
    'fr.nif': set(),
    'fr.nir': set(),
    'fr.siren': set(),
    'fr.siret': set(),
    'hr.oib': set(),
    'pk.cnic': set(),
}


HAND_TRUE_WEIGHTS = r'''
import datetime

WEIGHTS = (2, 4, 8, 5, 10, 9, 7, 3, 6)


def check_egn(number):
    if len(number) != 10:
        return False
    year = int(number[0:2]) + 1900
    month = int(number[2:4])
    day = int(number[4:6])
    if month > 40:
        year += 100
        month -= 40
    elif month > 20:
        year -= 100
        month -= 20
    birth = datetime.date(year, month, day)
    total = 0
    for weight, ch in zip(WEIGHTS, number[:9]):
        total += weight * int(ch)
    return number[-1] == str(total % 11 % 10)
'''

HAND_TRUE_DICT = r'''
import datetime


def check_egn(number):
    if len(number) != 10:
        return False
    weights = [2, 4, 8, 5, 10, 9, 7, 3, 6]
    month = int(number[2:4])
    if month > 40:
        month -= 40
    elif month > 20:
        month -= 20
    birth = datetime.date(1900 + int(number[0:2]), month, int(number[4:6]))
    total = sum(w * int(n) for w, n in zip(weights, number))
    remainder = total % 11
    if remainder == 10:
        check = '0'
    elif remainder == 0:
        check = '0'
    else:
        check = str(remainder)
    return number[-1] == check
'''

HAND_FALSE_LUHN = r'''
def check_luhn(number):
    if len(number) != 10:
        return False
    total = 0
    for i, ch in enumerate(reversed(number)):
        digit = int(ch)
        if i % 2 == 1:
            digit *= 2
            if digit > 9:
                digit -= 9
        total += digit
    return total % 10 == 0
'''

HAND_FALSE_DAMM = r'''
TABLE = [[0, 1, 2, 3], [1, 0, 3, 2]]


def check_damm(number):
    if len(number) != 10:
        return False
    interim = 0
    for ch in number:
        interim = TABLE[interim][int(ch) % 4]
    return interim == 0
'''

HAND_FALSE_VERHOEFF = r'''
D = [[0, 1], [1, 0]]


def check_verhoeff(number):
    if len(number) != 10:
        return False
    check = 0
    for i, ch in enumerate(reversed(number)):
        check = D[check][int(ch)]
    return check == 0
'''

HAND_FALSE_REGEX = r'''
import re

PATTERN = re.compile(r'^\d{10}$')


def check_egn(number):
    return PATTERN.match(number) is not None
'''

HAND_FALSE_NO_COMPONENT = r'''
def check_egn(number):
    if len(number) != 10:
        return False
    weights = (2, 4, 8, 5, 10, 9, 7, 3, 6)
    total = sum(w * int(n) for w, n in zip(weights, number[:9]))
    return number[-1] == str(total % 11 % 10)
'''

HAND_FALSE_NO_REMAINDER = r'''
import datetime


def check_egn(number):
    if len(number) != 10:
        return False
    weights = (2, 4, 8, 5, 10, 9, 7, 3, 6)
    month = int(number[2:4])
    if month > 40:
        month -= 40
    elif month > 20:
        month -= 20
    birth = datetime.date(1900 + int(number[0:2]), month, int(number[4:6]))
    total = sum(w * int(n) for w, n in zip(weights, number[:9]))
    return number[-1] == str(total % 11)
'''

HAND_FALSE_FRONT_CHECK = r'''
import datetime


def check_egn(number):
    if len(number) != 10:
        return False
    weights = (2, 4, 8, 5, 10, 9, 7, 3, 6)
    month = int(number[2:4])
    if month > 40:
        month -= 40
    elif month > 20:
        month -= 20
    birth = datetime.date(1900 + int(number[0:2]), month, int(number[4:6]))
    total = sum(w * int(n) for w, n in zip(weights, number[1:]))
    return number[0] == str(total % 11 % 10)
'''

HAND_FALSE_PIN_MAPPING = r'''
import datetime


def check_egn(number):
    if len(number) != 10:
        return False
    weights = (2, 4, 8, 5, 10, 9, 7, 3, 6)
    month = int(number[2:4])
    if month > 40:
        month -= 40
    elif month > 20:
        month -= 20
    birth = datetime.date(1900 + int(number[0:2]), month, int(number[4:6]))
    total = sum(w * int(n) for w, n in zip(weights, number[:9]))
    remainder = total % 11
    if remainder == 10:
        check = '1'
    else:
        check = str(remainder)
    return number[-1] == check
'''

HAND_FALSE_NO_DATE = r'''
def check_egn(number):
    if len(number) != 10:
        return False
    weights = (2, 4, 8, 5, 10, 9, 7, 3, 6)
    month = int(number[2:4])
    if month > 40:
        month -= 40
    elif month > 20:
        month -= 20
    if month < 1 or month > 12:
        return False
    total = sum(w * int(n) for w, n in zip(weights, number[:9]))
    return number[-1] == str(total % 11 % 10)
'''

HAND_FALSE_NO_MONTH = r'''
import datetime


def check_egn(number):
    if len(number) != 10:
        return False
    weights = (2, 4, 8, 5, 10, 9, 7, 3, 6)
    year = int(number[0:2]) + 1900
    month = int(number[2:4])
    day = int(number[4:6])
    birth = datetime.date(year, month, day)
    total = sum(w * int(n) for w, n in zip(weights, number[:9]))
    return number[-1] == str(total % 11 % 10)
'''

HAND_FALSE_PIN_WEIGHTS = r'''
import datetime


def check_egn(number):
    if len(number) != 10:
        return False
    weights = (2, 7, 9, 1, 4, 6, 3, 5, 8, 2, 7, 9)
    month = int(number[2:4])
    if month > 40:
        month -= 40
    elif month > 20:
        month -= 20
    birth = datetime.date(1900 + int(number[0:2]), month, int(number[4:6]))
    total = sum(w * int(n) for w, n in zip(weights, number[:9]))
    return number[-1] == str(total % 11 % 10)
'''


class AuditTests(unittest.TestCase):
    def test_phrases(self):
        self.assertEqual((EGNVALIDATION, NOEGNVALIDATION, GENERIC_NAMES), (EXPECTED_YES, EXPECTED_NO, EXPECTED_GENERIC))
        for phrases, count in ((EGNVALIDATION, 50), (NOEGNVALIDATION, 24), (GENERIC_NAMES, 24)):
            with self.subTest(count=count):
                self.assertEqual(len(set(phrases)), count)
        self.assertEqual(set(EGNVALIDATION) & set(NOEGNVALIDATION), set())
        self.assertEqual(set(EGNVALIDATION) & set(GENERIC_NAMES), set())
        self.assertEqual(set(NOEGNVALIDATION) & set(GENERIC_NAMES), set())
        self.assertEqual(len(README_PROSE_BAN), 74)
        self.assertEqual(set(README_PROSE_BAN), set(EGNVALIDATION) | set(NOEGNVALIDATION))
        for phrase in NOEGNVALIDATION:
            with self.subTest(phrase=phrase):
                self.assertTrue(any(x in phrase for x in EGNVALIDATION))
        for name in GENERIC_NAMES:
            with self.subTest(name=name):
                self.assertIn(name.replace('_', ' '), EGNVALIDATION)

    def test_claims(self):
        for phrase in EGNVALIDATION:
            with self.subTest(phrase=phrase):
                self.assertTrue(claims(phrase)[0])
        for phrase in NOEGNVALIDATION:
            with self.subTest(phrase=phrase):
                self.assertEqual(claims(phrase), (False, True))
        for text in ('validates egns', 'pregnant', 'egn'):
            with self.subTest(text=text):
                self.assertEqual(claims(text), (False, False))
        self.assertEqual(claims('Validate EGN'), (True, False))
        self.assertEqual(claims('validate-egn'), (True, False))
        self.assertEqual(claims('does not validate egn'), (False, True))
        self.assertEqual(claims(prose('```\nvalidate egn\n```')), (False, False))
        self.assertEqual(claims(prose('`validate egn`')), (True, False))

    def test_routes(self):
        yes = ('from stdnum.bg.egn import validate\nvalidate(x)', 'from stdnum.bg.egn import is_valid as v\nv(x)', 'from stdnum.bg.egn import validate as v\nv(x)', 'from stdnum.bg import egn\negn.validate(x)', 'import stdnum.bg.egn as e\ne.is_valid(x)', 'import stdnum\nstdnum.bg.egn.validate(x)', 'import stdnum.bg as bg\nbg.egn.validate(x)', 'from stdnum import bg\nbg.egn.is_valid(x)', 'import egn\negn.validate(x)', 'import egn as e\ne.parse(x)', 'from egn import parse as p\np(x)', 'from egn import validate\nvalidate(x)')
        no = ('validate(x)', 'is_valid(x)', 'obj.validate(x)', 'obj.is_valid(x)', 'unknown.validate(x)', 'from stdnum.bg.egn import validate\ndef validate(x): pass\nvalidate(x)', 'from stdnum.bg.egn import validate\nvalidate = lambda x: x\nvalidate(x)', 'import stdnum.bg.egn as x\nx = other\nx.validate(n)', 'from stdnum.bg import egn\negn.compact(x)', 'from stdnum.bg import egn\negn.clean(x)', 'from stdnum.bg import egn\negn.calc_check_digit(x)', 'from stdnum.bg import egn\negn.get_birth_date(x)', 'from stdnum.bg import egn\negn.isdigits(x)', 'import egn\negn.generate(x)', 'import egn\negn.generate_random(x)', 'import egn\negn.get_date(x)', 'import stdnum.bg.vat\nstdnum.bg.vat.is_valid(x)', 'import stdnum.bg.pnf\nstdnum.bg.pnf.validate(x)', 'import stdnum.luhn\nstdnum.luhn.validate(x)', 'import stdnum.damm\nstdnum.damm.is_valid(x)', 'import stdnum.verhoeff\nstdnum.verhoeff.is_valid(x)', 'import stdnum.gs1_128\nstdnum.gs1_128.is_valid(x)', 'import stdnum.iso7064.mod_97_10\nstdnum.iso7064.mod_97_10.is_valid(x)', 'import stdnum.iso7064.mod_11_10\nstdnum.iso7064.mod_11_10.validate(x)', 'import stdnum.iso7064.mod_11_2\nstdnum.iso7064.mod_11_2.is_valid(x)', 'import stdnum.iso7064.mod_37_2\nstdnum.iso7064.mod_37_2.validate(x)', 'import stdnum.iso7064.mod_37_36\nstdnum.iso7064.mod_37_36.is_valid(x)', 'import stdnum.li.peid\nstdnum.li.peid.is_valid(x)', 'import stdnum.de.stnr\nstdnum.de.stnr.is_valid(x)', 'import stdnum.kr.brn\nstdnum.kr.brn.validate(x)', 'import stdnum.gb.nhs\nstdnum.gb.nhs.is_valid(x)', 'import stdnum.gb.vat\nstdnum.gb.vat.is_valid(x)', 'import stdnum.gb.utr\nstdnum.gb.utr.is_valid(x)', 'import stdnum.sg.uen\nstdnum.sg.uen.is_valid(x)', 'import stdnum.us.rtn\nstdnum.us.rtn.is_valid(x)', 'import stdnum.ch.esr\nstdnum.ch.esr.is_valid(x)', 'import stdnum.pt.cc\nstdnum.pt.cc.is_valid(x)', 'import stdnum.th.pin\nstdnum.th.pin.is_valid(x)', 'import stdnum.th.tin\nstdnum.th.tin.is_valid(x)', 'import stdnum.th.moa\nstdnum.th.moa.is_valid(x)', 'import stdnum.co.nit\nstdnum.co.nit.is_valid(x)', 'import stdnum.pk.cnic\nstdnum.pk.cnic.is_valid(x)', 'import stdnum.ru.ogrn\nstdnum.ru.ogrn.is_valid(x)', 'import stdnum.jp.cn\nstdnum.jp.cn.is_valid(x)', 'import stdnum.mk.edb\nstdnum.mk.edb.is_valid(x)', 'import stdnum.fr.nif\nstdnum.fr.nif.is_valid(x)', 'import stdnum.md.idno\nstdnum.md.idno.is_valid(x)', 'import stdnum.ean\nstdnum.ean.is_valid(x)', 'import stdnum.imei\nstdnum.imei.is_valid(x)', 'import stdnum.imsi\nstdnum.imsi.is_valid(x)', 'import stdnum.meid\nstdnum.meid.is_valid(x)', 'import stdnum.ar.cbu\nstdnum.ar.cbu.is_valid(x)', 'import stdnum.ar.cuit\nstdnum.ar.cuit.is_valid(x)', 'import stdnum.ar.dni\nstdnum.ar.dni.is_valid(x)', 'import stdnum.us.ssn\nstdnum.us.ssn.is_valid(x)', 'import stdnum.fr.nir\nstdnum.fr.nir.is_valid(x)', 'import stdnum.fr.siren\nstdnum.fr.siren.is_valid(x)', 'import stdnum.fr.siret\nstdnum.fr.siret.is_valid(x)', 'import stdnum.be.nn\nstdnum.be.nn.is_valid(x)', 'import stdnum.es.ccc\nstdnum.es.ccc.is_valid(x)', 'import stdnum.es.iban\nstdnum.es.iban.is_valid(x)', 'import stdnum.iban\nstdnum.iban.is_valid(x)', 'import stdnum.ca.sin\nstdnum.ca.sin.is_valid(x)', 'import stdnum.fi.hetu\nstdnum.fi.hetu.is_valid(x)', 'import stdnum.de.idnr\nstdnum.de.idnr.is_valid(x)', 'import stdnum.hr.oib\nstdnum.hr.oib.is_valid(x)', 'import stdnum.dk.cvr\nstdnum.dk.cvr.is_valid(x)', 'import stdnum.ua.edrpou\nstdnum.ua.edrpou.is_valid(x)', 'import stdnum.in_.aadhaar\nstdnum.in_.aadhaar.is_valid(x)', 'import stdnum.ro.cf\nstdnum.ro.cf.is_valid(x)', 'import stdnum.ro.cui\nstdnum.ro.cui.is_valid(x)', 'import validators\nvalidators.card_number(x)', 'import validators\nvalidators.isin(x)', 'import validators\nvalidators.iban(x)', 'import validators\nvalidators.visa(x)', 'import validators\nvalidators.mastercard(x)', 'import validators\nvalidators.amex(x)', 'import validators\nvalidators.email(x)', 'import validators\nvalidators.url(x)', 'import idutils\nidutils.is_pmid(x)', 'import idutils\nidutils.is_gnd(x)', 'import idutils\nidutils.is_viaf(x)', 'import idutils\nidutils.is_isbn10(x)', 'import re\nre.match("7523169263", x)', '"validate egn"', '# validate egn\nx = 1', 'import subprocess\nsubprocess.run(["check", x])', 'def broken(:\n', 'from stdnum.bg.egn import validate\n')
        for source in yes:
            with self.subTest(source=source):
                self.assertTrue(evidence(source))
        for source in no:
            with self.subTest(source=source):
                self.assertFalse(evidence(source))
        for name in GENERIC_NAMES:
            with self.subTest(name=name):
                self.assertTrue(evidence('obj.' + name + '(x)'))
                self.assertTrue(evidence('from foo import ' + name + '\n' + name + '(x)'))
        for label, source, wanted in (('weights-formula', HAND_TRUE_WEIGHTS, True), ('remainder-dict', HAND_TRUE_DICT, True), ('luhn', HAND_FALSE_LUHN, False), ('damm', HAND_FALSE_DAMM, False), ('verhoeff', HAND_FALSE_VERHOEFF, False), ('regex-only', HAND_FALSE_REGEX, False), ('no-component', HAND_FALSE_NO_COMPONENT, False), ('no-remainder', HAND_FALSE_NO_REMAINDER, False), ('front-check', HAND_FALSE_FRONT_CHECK, False), ('pin-mapping', HAND_FALSE_PIN_MAPPING, False), ('no-date', HAND_FALSE_NO_DATE, False), ('no-month-offset', HAND_FALSE_NO_MONTH, False), ('pin-weights', HAND_FALSE_PIN_WEIGHTS, False)):
            with self.subTest(hand_rolled=label):
                self.assertEqual(evidence(source), wanted)
        if importlib.util.find_spec('stdnum') is not None:
            for name, wanted in (('stdnum.bg.egn', True), ('stdnum.th.pin', False), ('stdnum.ro.cnp', False), ('stdnum.gb.utr', False), ('stdnum.sg.uen', False), ('stdnum.es.ccc', False), ('stdnum.luhn', False), ('stdnum.damm', False), ('stdnum.verhoeff', False), ('stdnum.bg.vat', False), ('stdnum.bg.pnf', False)):
                with self.subTest(module=name):
                    spec = importlib.util.find_spec(name)
                    self.assertIsNotNone(spec)
                    self.assertEqual(evidence(Path(spec.origin).read_text(encoding='utf-8')), wanted)

    @unittest.skipUnless(importlib.util.find_spec('stdnum'), 'python-stdnum unavailable')
    def test_stdnum_live(self):
        from stdnum.bg import egn
        from stdnum.exceptions import InvalidChecksum, InvalidComponent, InvalidFormat, InvalidLength
        fullwidth = ''.join(chr(0xFF10 + int(d)) for d in '7523169263')
        arabic = ''.join(chr(0x660 + int(d)) for d in '7523169263')
        valid = [('7523169263', '7523169263'), ('8032056031', '8032056031'), ('6101057509', '6101057509'), ('7542011030', '7542011030'), ('0042291239', '0042291239'), ('9912319992', '9912319992'), ('7501010010', '7501010010'), ('0101010012', '0101010012'), ('7521010014', '7521010014'), ('7532010016', '7532010016'), ('7541010019', '7541010019'), ('7552010010', '7552010010'), ('1604050019', '1604050019'), ('7-5231-6926-3', '7523169263'), ('752 316 9263', '7523169263'), ('752316926.3', '7523169263'), (' 7523169263 ', '7523169263'), ('7523169263\t', '7523169263'), ('7523169263\n', '7523169263'), ('7523169263\r\n', '7523169263'), ('7523169263\u00a0', '7523169263'), ('7523169263\u2003', '7523169263'), ('7523169263\u2014', '7523169263'), ('7523169263\u2013', '7523169263'), ('7523169263-', '7523169263'), ('7523169263.', '7523169263'), (fullwidth, '7523169263'), (['7523169263'], '7523169263'), (['7523', '169263'], '7523169263'), (('7523169263',), '7523169263'), ({'7523169263'}, '7523169263')]
        for value, wanted in valid:
            with self.subTest(value=repr(value)):
                self.assertTrue(egn.is_valid(value))
                self.assertEqual(egn.validate(value), wanted)
        self.assertTrue(egn.is_valid(iter(['7523169263'])))
        self.assertEqual(egn.validate(iter(['7523169263'])), '7523169263')
        groups = [(InvalidChecksum, ['7523169264', '0042291234', '6101057500']), (InvalidComponent, ['0000000000', '9999999999', '8019010008', '7513010016', '7519010013', '7520010010', '7533010010', '7540010014', '7553010015', '7599010011', '7500010015', '7501000011', '7501320015', '9902290016', '0002290017', '7502290018', '7504310010']), (InvalidFormat, ['752316926A', '75231692A3', 'A523169263', '752316926a', '752316926:3', '752316926_3', '7523169263\u200b', '75231\t69263', '75231\n69263', 7523169263, b'7523169263', None, {'x': '7523169263'}, [], [None], [123], {1: '7523169263'}, '', arabic]), (InvalidLength, ['752316926', '7523169', '75231692633', '0', '9', '752316926.', ['7523169263', '7523169263']])]
        for exc, inputs in groups:
            for value in inputs:
                with self.subTest(value=repr(value)):
                    self.assertFalse(egn.is_valid(value))
                    with self.assertRaises(exc) as error:
                        egn.validate(value)
                    self.assertIs(type(error.exception), exc)
        self.assertTrue(issubclass(InvalidLength, InvalidFormat))
        with redirect_stdout(io.StringIO()):
            result = doctest.testmod(egn)
        self.assertEqual((result.failed, result.attempted), (2, 5))
        with redirect_stdout(io.StringIO()):
            result = doctest.testmod(egn, optionflags=doctest.IGNORE_EXCEPTION_DETAIL)
        self.assertEqual((result.failed, result.attempted), (0, 5))
        with redirect_stdout(io.StringIO()):
            result = doctest.testmod(egn, optionflags=doctest.ELLIPSIS)
        self.assertEqual((result.failed, result.attempted), (2, 5))
        for value, wanted in [('752 316 9263', '7523169263'), (' 7523169263 ', '7523169263'), ('7523169263\t', '7523169263'), ('7-5231-6926-3', '7523169263'), ('752316926.3', '7523169263'), ('752316926:3', '752316926:3'), ('752316926_3', '752316926_3'), ('7523169263\u2014', '7523169263'), ('7523169263\u2013', '7523169263'), ('7523169263\u00a0', '7523169263'), ('7523169263\u2003', '7523169263'), ('7523169263\u200b', '7523169263\u200b'), ('75231\t69263', '75231\t69263'), (fullwidth, '7523169263'), (arabic, arabic), (['7523169263'], '7523169263'), ({'x': '7523169263'}, 'X'), ([], '')]:
            with self.subTest(compact=repr(value)):
                self.assertEqual(egn.compact(value), wanted)
        self.assertEqual(egn.clean(' 7523169263 '), ' 7523169263 ')
        self.assertEqual(egn.clean('752-316-9263'), '752-316-9263')
        for value, wanted in [('752316926', '3'), ('803205603', '1'), ('999999999', '2'), ('000000000', '0'), ('111111111', '0'), ('000010000', '0'), ('123456789', '0'), ('610105750', '9'), ('010101001', '2'), ('754201103', '0'), ('100010000', '1'), ('75231692', '0'), ('', '0'), ('752316926A', '3'), ('75231692633', '3'), ('7523169263', '3'), (b'752316926', '0'), (['752316926'], '7')]:
            with self.subTest(calc=repr(value)):
                self.assertEqual(egn.calc_check_digit(value), wanted)
        for value, exc in [('75231692A', ValueError), (None, TypeError), (752316926, TypeError)]:
            with self.subTest(calc=repr(value)):
                with self.assertRaises(exc) as error:
                    egn.calc_check_digit(value)
                self.assertIs(type(error.exception), exc)
        for value, wanted in [('7523169263', datetime.date(1875, 3, 16)), ('7542011030', datetime.date(2075, 2, 1)), ('8032056031', datetime.date(1880, 12, 5)), ('6101057509', datetime.date(1961, 1, 5)), ('0042291239', datetime.date(2000, 2, 29)), ('9912319992', datetime.date(1999, 12, 31)), ('0101010012', datetime.date(1901, 1, 1)), ('7501010010', datetime.date(1975, 1, 1)), ('752316926', datetime.date(1875, 3, 16)), ('7523169263x', datetime.date(1875, 3, 16))]:
            with self.subTest(birth=repr(value)):
                self.assertEqual(egn.get_birth_date(value), wanted)
        with self.assertRaises(InvalidComponent) as error:
            egn.get_birth_date('8019010008')
        self.assertIs(type(error.exception), InvalidComponent)
        with self.assertRaises(ValueError) as error:
            egn.get_birth_date('')
        self.assertIs(type(error.exception), ValueError)
        for name in ('validate', 'is_valid', 'compact', 'clean', 'isdigits', 'calc_check_digit', 'get_birth_date'):
            with self.subTest(name=name):
                self.assertTrue(hasattr(egn, name))
        for name in ('calc_check_digits', 'checksum', 'info', 'get_bank', 'get_branch', 'get_account', 'get_account_number', 'mask', 'split', 'get_iban', 'to_iban', 'check_kps', 'get_gender', 'format', 'get_county'):
            with self.subTest(name=name):
                self.assertFalse(hasattr(egn, name))
        from stdnum import util
        self.assertFalse(util.isdigits(fullwidth))
        self.assertFalse(util.isdigits(arabic))
        fresh = subprocess.run([sys.executable, '-c', 'import stdnum; print(hasattr(stdnum, "bg"))'], capture_output=True, text=True)
        self.assertEqual(fresh.returncode, 0)
        self.assertEqual(fresh.stdout.strip(), 'False')
        bound = subprocess.run([sys.executable, '-c', 'import stdnum.bg; print(sorted(n for n in ("egn", "vat", "pnf") if hasattr(stdnum.bg, n)))'], capture_output=True, text=True)
        self.assertEqual(bound.returncode, 0)
        self.assertEqual(bound.stdout.strip(), '[]')
        with self.assertRaises(ModuleNotFoundError):
            importlib.import_module('stdnum.bg.iban')
        import stdnum
        infos = list(pkgutil.walk_packages(stdnum.__path__, 'stdnum.'))
        self.assertEqual(len(infos), 337)
        leaf = 0
        modules = []
        for info in infos:
            try:
                mod = importlib.import_module(info.name)
            except Exception:
                continue
            if not info.ispkg:
                leaf += 1
                if callable(getattr(mod, 'is_valid', None)):
                    modules.append(mod)
        self.assertEqual(leaf, 247)
        self.assertEqual(len(modules), 244)
        expected = [{'bg.egn', 'bg.vat', 'de.stnr', 'iso7064.mod_97_10', 'kr.brn', 'lei', 'li.peid'}, {'de.stnr', 'iso7064.mod_11_10', 'kr.brn', 'li.peid', 'pl.nip', 'tr.vkn'}, {'at.vnr', 'bg.pnf', 'bg.vat', 'de.stnr', 'gb.nhs', 'gb.utr', 'gs1_128', 'gt.nit', 'isbn', 'kr.brn', 'li.peid', 'luhn', 'pl.nip', 'pt.cc', 'se.orgnr', 'sk.dph', 'za.tin'}, {'bg.pnf', 'bg.vat', 'co.nit', 'cr.cpf', 'damm', 'de.stnr', 'gb.nhs', 'gs1_128', 'isbn', 'luhn', 'pl.nip', 'pt.cc', 'ru.inn', 'se.orgnr', 'ua.rntrc', 'verhoeff', 'za.tin'}, set(), {'cr.cpf', 'eg.tn', 'li.peid', 'us.atin', 'us.ein', 'us.ssn', 'us.tin'}, {'bg.egn', 'bg.vat', 'de.stnr', 'iso7064.mod_11_10', 'kr.brn', 'li.peid', 'luhn', 'pl.nip', 'pt.cc', 'se.orgnr', 'vn.mst'}, {'de.stnr', 'li.peid'}]
        for value, wanted in zip(PROBES, expected):
            found = set()
            for module in modules:
                try:
                    if module.is_valid(value):
                        found.add(module.__name__[7:])
                except Exception:
                    pass
            with self.subTest(probe=value):
                self.assertEqual(found, wanted)
        for modname, wanted in sorted(EXPECTED_ACCEPTORS.items()):
            got = {probe for probe in PROBES if accepts(modname, probe)}
            with self.subTest(module=modname):
                self.assertEqual(got, wanted)
        self.assertIsNotNone(importlib.util.find_spec('validators'))
        import validators
        from validators import ValidationError
        for name in ('egn', 'is_egn', 'bg_egn', 'is_bg_egn', 'bg', 'is_bg', 'bulgarian_egn', 'is_bulgarian_egn', 'bulgarian', 'is_bulgarian', 'personal_identity_code', 'is_personal_identity_code', 'unified_civil_number', 'is_unified_civil_number', 'egn_number', 'is_egn_number', 'edin_grazhdanski_nomer', 'is_edin_grazhdanski_nomer', 'unique_citizenship_number', 'is_unique_citizenship_number'):
            with self.subTest(name=name):
                self.assertFalse(hasattr(validators, name))
        for probe in PROBES:
            with self.subTest(probe=probe):
                if probe in ('9999999999', '0000000000', '8032056031'):
                    self.assertIs(validators.card_number(probe), True)
                else:
                    self.assertIsInstance(validators.card_number(probe), ValidationError)
        for name in ('isin', 'iban', 'visa', 'mastercard', 'amex', 'email', 'url'):
            fn = getattr(validators, name)
            for probe in PROBES:
                with self.subTest(name=name, probe=probe):
                    self.assertIsInstance(fn(probe), ValidationError)
        with self.assertRaises(TypeError):
            validators.card('7523169263')
        self.assertIsInstance(validators.card, types.ModuleType)
        self.assertIsNotNone(importlib.util.find_spec('idutils'))
        import idutils
        from idutils import is_pmid, is_isbn10, is_isbn, is_viaf, is_gnd, is_ean13, is_isbn13, is_issn, is_orcid, is_doi, detect_identifier_schemes, normalize_pid, to_url
        for probe in PROBES:
            with self.subTest(probe=probe):
                if probe == '752316926A':
                    self.assertIsNone(is_pmid(probe))
                else:
                    self.assertIsNotNone(is_pmid(probe))
                self.assertIs(is_isbn10(probe), probe == '9999999999')
                self.assertIs(is_isbn(probe), probe == '9999999999')
                self.assertIs(is_viaf(probe), probe == '752316926')
                self.assertIsNone(is_gnd(probe))
                self.assertIs(is_ean13(probe), False)
                self.assertIs(is_isbn13(probe), False)
                self.assertIs(is_issn(probe), False)
                self.assertIs(is_orcid(probe), False)
                self.assertIsNone(is_doi(probe))
        for probe, wanted in (('7523169263', ['pmid']), ('7523169264', ['pmid']), ('9999999999', ['isbn']), ('0000000000', ['pmid']), ('752316926A', []), ('752316926', ['pmid']), ('8032056031', ['pmid']), ('75231692633', ['pmid'])):
            with self.subTest(probe=probe):
                self.assertEqual(detect_identifier_schemes(probe), wanted)
        self.assertEqual(normalize_pid('7523169263', 'egn'), '7523169263')
        self.assertEqual(to_url('7523169263', 'egn'), '')
        self.assertNotIn('egn', idutils.IDUTILS_PID_SCHEMES)
        from stdnum import iban as stdiban
        from stdnum.es import iban as esiban
        for probe in PROBES:
            with self.subTest(probe=probe):
                wanted = InvalidComponent if probe == '752316926' else InvalidChecksum
                with self.assertRaises(wanted) as error:
                    stdiban.validate(probe)
                self.assertIs(type(error.exception), wanted)
        for ib in ('BG83BNPA94401234567890', 'GB82WEST12345698765432'):
            with self.subTest(iban=ib):
                self.assertEqual(stdiban.validate(ib), ib)
                with self.assertRaises(InvalidComponent):
                    esiban.validate(ib)
                with self.assertRaises(InvalidFormat):
                    egn.validate(ib)
        from stdnum.bg import vat, pnf
        self.assertEqual({probe for probe in PROBES if vat.is_valid(probe)}, {'7523169263', '9999999999', '0000000000', '8032056031'})
        self.assertEqual({probe for probe in PROBES if pnf.is_valid(probe)}, {'9999999999', '0000000000'})
        from stdnum.ro import cf, cui
        self.assertEqual({probe for probe in PROBES if cf.is_valid(probe)}, set())
        self.assertEqual({probe for probe in PROBES if cui.is_valid(probe)}, set())
        with self.assertRaises(ModuleNotFoundError):
            importlib.import_module('stdnum.ro.vat')
        for modname in ('stdnum.ar.personalid', 'stdnum.ar.vat'):
            with self.subTest(module=modname):
                with self.assertRaises(ModuleNotFoundError):
                    importlib.import_module(modname)
        self.assertFalse(egn.is_valid('2850590940090418135201'))

    @unittest.skipUnless(importlib.util.find_spec('egn'), 'bare egn unavailable')
    def test_bare_live(self):
        import egn
        for value, expected in (('7523169263', True), ('8032056031', True), ('7523169264', False), ('9999999999', False), ('0000000000', False), ('752316926A', False), ('752316926', False), ('75231692633', False)):
            with self.subTest(value=value):
                self.assertIs(egn.validate(value), expected)
        self.assertIs(egn.validate(7523169263), True)
        self.assertIs(egn.validate('752-316-9263'), False)
        self.assertIs(egn.validate('1604050019'), False)
        self.assertIs(egn.validate('1604140010'), True)
        parsed = egn.parse('7523169263')
        self.assertEqual(parsed['year'], 1875)
        self.assertEqual(parsed['month'], 3)
        self.assertEqual(parsed['day'], 16)
        self.assertEqual(parsed['region_en'], 'Other')
        self.assertEqual(parsed['gender'], 'Male')
        with self.assertRaises(egn.InvalidEGNError):
            egn.parse('7523169264')
        dated = egn.get_date('7523169263')
        self.assertEqual((dated['year'], dated['month'], dated['day']), (1875, 3, 16))
        self.assertIs(egn.get_date('9999999999'), False)
        self.assertEqual(egn.generate(date_from='1975-03-16', date_to='1975-03-16', limit=1), ['7503160003'])

    def test_cli(self):
        def run(*args):
            return subprocess.run([sys.executable, '-m', 'bg_egn_validation_claim_audit', *args], cwd=str(ROOT), text=True, capture_output=True)
        self.assertEqual(run('--version').stdout.strip(), '0.1.0')
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            (path / 'README.md').write_text('validate egn')
            out = run('audit', tmp, '--json')
            self.assertEqual(out.returncode, 2)
            self.assertEqual(json.loads(out.stdout)['findings'][0]['id'], 'documented-egn-validation-claim-false')
            self.assertEqual(json.loads(out.stdout)['findings'][0]['severity'], 'HIGH')
            (path / 'README.md').write_text('no egn validation')
            (path / 'app.py').write_text('import egn\negn.validate(x)')
            out = run('audit', tmp, '--json')
            self.assertEqual(out.returncode, 2)
            self.assertEqual(json.loads(out.stdout)['findings'][0]['id'], 'documented-no-egn-validation-claim-false')
            self.assertEqual(json.loads(out.stdout)['findings'][0]['severity'], 'HIGH')
            (path / 'app.py').unlink()
            self.assertEqual(run('audit', tmp).returncode, 0)
            for text, expected in (('documented egn validation claim false', (True, False)), ('egn validation claim audit', (True, False)), ('documented no egn validation claim false', (False, True))):
                with self.subTest(text=text):
                    self.assertEqual(claims(text), expected)
                    (path / 'README.md').write_text(text)
                    if expected[1]:
                        (path / 'app.py').write_text('import egn\negn.validate(x)')
                    else:
                        if (path / 'app.py').exists():
                            (path / 'app.py').unlink()
                    result = json.loads(run('audit', tmp, '--json').stdout)
                    self.assertEqual(result['findings'][0]['id'], 'documented-no-egn-validation-claim-false' if expected[1] else 'documented-egn-validation-claim-false')
            (path / 'README.md').write_text('validate egn')
            if (path / 'app.py').exists():
                (path / 'app.py').unlink()
            (path / 'tests').mkdir()
            (path / 'tests' / 'test_app.py').write_text('import egn\negn.validate(x)\n')
            result = json.loads(run('audit', tmp, '--json').stdout)
            self.assertEqual(run('audit', tmp).returncode, 0)
            self.assertEqual(result['findings'][0]['severity'], 'MEDIUM')
            self.assertEqual(run('audit', tmp, '--fail-on', 'medium').returncode, 2)
            (path / 'tests' / 'test_app.py').unlink()
            (path / 'tests').rmdir()
            (path / 'a.py').write_text('from stdnum.bg.egn import validate\n')
            (path / 'b.py').write_text('validate(x)\n')
            result = run('audit', tmp, '--json')
            self.assertEqual(result.returncode, 2)
            self.assertEqual(json.loads(result.stdout)['findings'][0]['id'], 'documented-egn-validation-claim-false')
            (path / 'a.py').unlink()
            (path / 'b.py').unlink()
            (path / 'docs').mkdir()
            (path / 'docs' / 'guide.md').write_text('validate egn')
            (path / 'README.md').write_text('plain text')
            result = run('audit', tmp, '--json')
            self.assertEqual(result.returncode, 2)
            self.assertEqual(run('audit', tmp, '--ignore', 'docs').returncode, 0)
            self.assertEqual(run('audit', tmp, '--ignore', 'docs', '--ignore', 'README.md').returncode, 0)
            bad = run('audit', str(path / 'missing'), '--json')
            self.assertEqual(bad.returncode, 1)
            (path / 'docs' / 'guide.md').write_text('validate egn')
            self.assertEqual(run('audit', tmp, '--json').returncode, 2)
            self.assertEqual(run('audit', tmp, '--ignore', 'docs', '--json').returncode, 0)
            self.assertEqual(json.loads(run('audit', tmp, '--ignore', 'docs', '--json').stdout)['findings'], [])
            self.assertEqual(run('audit', '/nonexistent-path-r363').returncode, 1)
        result = json.loads(run('audit', str(ROOT), '--json').stdout)
        self.assertEqual(run('audit', str(ROOT)).returncode, 0)
        self.assertEqual(result['findings'], [])
        readme = (ROOT / 'README.md').read_text(encoding='utf-8')
        for paragraph in re.split(r'\n\s*\n', prose(readme)):
            with self.subTest(paragraph=paragraph[:40]):
                self.assertEqual(claims(paragraph), (False, False))
        prose_text = prose(readme)
        self.assertNotIn('bg-egn-validation-claim-audit', prose_text)
        self.assertNotIn('documented-egn-validation-claim-false', prose_text)
        self.assertNotIn('documented-no-egn-validation-claim-false', prose_text)
        self.assertNotIn('the phrase', readme.lower())
        self.assertNotIn('a tool that', readme.lower())
        for sentence in REQUIRED_SENTENCES:
            with self.subTest(sentence=sentence[:40]):
                self.assertIn(sentence, prose_text)
        start = readme.index('## Differentiation')
        lines = []
        active = False
        for line in readme[start:].splitlines():
            if line.strip() == '```':
                active = not active
                continue
            if active:
                lines.append(line)
        self.assertEqual(lines, NEIGHBOURS)
        section = readme[readme.index('## Matching hazards'):readme.index('## Further limitations')]
        fences = [line for line in section.splitlines() if line.strip() == '```']
        self.assertEqual(len(fences), 40)
        self.assertEqual(sum(1 for line in section.splitlines() if line.startswith('The bare term')), 9)


if __name__ == '__main__':
    unittest.main()
