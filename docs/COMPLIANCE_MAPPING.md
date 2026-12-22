# US compliance control mapping

This matrix maps selected technical capabilities to specific references. Applicability
depends on the organization, data, and use case. Coverage describes implementation
evidence for this library. Regulatory compliance and certifications require
independent assessment.

| Regulation or framework | Reference and category | Applicability | PDP Shield implementation | Supporting evidence | Coverage | Remaining gaps | Official source |
| --- | --- | --- | --- | --- | --- | --- | --- |
| CCPA as amended by CPRA | Cal. Civ. Code § 1798.100(c) and 11 CCR § 7002(a), legal requirement | Businesses subject to the CCPA for covered processing | Remove or replace detected identifiers before a caller uses outbound text. | Original-span transformation and residual inspection tests. | Partial technical support | Organization-specific necessity and proportionality analysis, notices, rights handling, and service provider terms. | [CPPA regulations, § 7002](https://cppa.ca.gov/regulations/pdf/ccpa_regs_coic.pdf#page=13) |
| GLBA and FTC Safeguards Rule | 15 U.S.C. § 6801 and 16 CFR § 314.4(c), legal requirements | Financial institutions subject to the FTC rule, as applicable | Authenticated input-side rules block or transform selected identifiers before transmission to the mock. The journal records decision metadata. | Policy precedence, fail-closed, and validation tests. | Partial technical support | Institution-wide security program, risk assessment, access controls, encryption, service provider oversight, and monitoring. | [U.S. Code § 6801](https://uscode.house.gov/us/usc/119-154/t15/s6801/), [eCFR § 314.4](https://www.ecfr.gov/current/title-16/chapter-I/subchapter-C/part-314/section-314.4), [FTC implementation guide](https://www.ftc.gov/business-guidance/resources/ftc-safeguards-rule-what-your-business-needs-know) |
| FTC data security guidance | Protecting Personal Information, “Scale Down” and “Lock It,” guidance for businesses | Organizations handling personal information | Local input inspection and candidate metadata that omits identifier values. | Finding metadata and safe-error tests. | Partial alignment | Data inventory, retention, access controls, and an incident response plan. | [FTC Guide for Business](https://www.ftc.gov/business-guidance/resources/protecting-personal-information-guide-business) |
| NIST AI RMF 1.0 | MEASURE 2.10, voluntary framework | Organizations managing AI system risks | Document input privacy risks and test selected disclosure controls. | Threat model and synthetic detection/enforcement tests. | Partial support | System-level assessment, representative data, quantitative evaluation, and periodic reassessment. | [NIST AI RMF Core](https://airc.nist.gov/airmf-resources/airmf/5-sec-core/) |
| NIST Generative AI Profile | MS-2.10-001, voluntary suggested action | Organizations assessing privacy risk in generative AI | Input-focused synthetic fixtures exercise selected disclosure paths only. They do not constitute system-wide red teaming. | Tests for obfuscation, prompt instructions, residual detections, and exceptions. | Partial support | Full system red teaming, output monitoring, provider behavior, and training-data disclosure assessment. | [NIST AI 600-1](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.600-1.pdf) |
| PDP Shield reference policies | General privacy and financial services YAML, proposed organizational controls | A caller that chooses to adopt them | Machine-readable threshold and action rules with a fixed target destination. | Strict YAML tests and enforcement tests. | Implemented examples | Organizational review, calibration, deployment, and periodic ownership review. | [Example policies](../policies/) |

Separate future assessments may cover [SEC Regulation S-P](https://www.sec.gov/rules-regulations/2024/06/s7-05-23)
for SEC-covered institutions and the [HIPAA Security Rule](https://www.hhs.gov/hipaa/for-professionals/security/laws-regulations/index.html)
for covered entities and business associates handling electronic protected health
information. PCI DSS is an industry security standard with a distinct payment
environment scope and remains outside this matrix.

## Research-preview boundary

This preview supports local text inspection, configurable redaction and
blocking, an independent check for selected structured values, and metadata-only
auditing. Synthetic tests establish that those mechanisms execute. The historical v1.1 release-preparation diagnostic found complete phone-number
disclosure to the mock when the detector missed wide-spacing examples. The
rc2 replay closed those known cases. Treat the implementation as research
evidence of individual controls. It does not establish their effectiveness
for any regulated use or satisfy legal or organizational obligations by itself.
[Evaluation and security evidence](EVALUATION_REPORT.md)

System owners remain responsible for determining applicable law, lawful
processing, notices and rights, records of processing, incident handling,
access reviews, contracts and vendor safeguards, data retention across
systems, and independent assurance. The framework rows describe voluntary
risk management resources. The two YAML policies describe local example
decisions and convey no HIPAA, CCPA, or GLBA certification.
