# Gap: Regulatory and Legal Risk

This is the most significant blind spot in the ideation material. There is no analysis of the regulatory environment for AI in Australian health professional education.

## 1. Is This a Regulated Educational Product?

In Australia, pharmacy education is overseen by multiple bodies:

- **Pharmacy Board of Australia (PBA)** under AHPRA — sets competency standards
- **Australian Pharmacy Council (APC)** — accredits pharmacy programs
- **Individual universities** — set curricula within accreditation requirements

**Question you haven't answered:** If a university uses your tool for formative or summative assessment, does it need to be validated against APC accreditation standards? The APC has specific requirements for simulated patient encounters in pharmacy programs. If your product is used for assessment (not just practice), it may need formal validation.

**Action needed:** Contact the APC directly and ask whether an AI-based simulated patient tool would need to meet any specific accreditation criteria. This conversation should happen before you write a single line of production code.

## 2. TGA and Software as a Medical Device (SaMD)

The TGA (Therapeutic Goods Administration) regulates software that makes clinical decisions. Your tool recommends specific medications and provides clinical feedback.

**Key question:** Could this be classified as Software as a Medical Device under TGA regulations?

Likely not, because:
- It's an educational tool, not used for actual patient care
- It doesn't diagnose real patients or recommend treatments for real conditions

However, the boundary is blurry. If a practising pharmacist uses this for CPD (Continuing Professional Development) — which you mention as a monetisation path — and applies what they learned to a real patient, the regulatory picture changes. You should get a definitive legal opinion.

## 3. Professional Indemnity and Liability

**Scenario:** A student uses your tool, passes the AI assessment, goes to their placement, and makes a medication error based on something they learned (or failed to learn) in your simulator. The university argues that the AI assessment tool gave them a passing grade.

**Questions:**
- Who is liable? You? The university? The student?
- Do you need professional indemnity insurance?
- Should your terms of service explicitly disclaim that AI assessment is not equivalent to human expert assessment?
- Should the tool carry a visible disclaimer on every session?

This isn't hypothetical. The moment you sell to a university, you inherit liability risk. Your terms of service and privacy policy (mentioned briefly in `06_mvp_roadmap.md`) need serious legal attention.

## 4. AMH/eTG Licensing — Harder Than Implied

The documents acknowledge the need to license AMH and eTG content, but treat it as a "negotiate with the publisher" task. In practice:

- **Copyright:** Ingesting AMH/eTG content into a vector database for RAG may constitute reproduction under the Copyright Act 1968 (Cth). Even with a licence, using the content to train or ground an AI system may not be covered by a standard institutional subscription.
- **Terms of use:** AMH and eTG institutional subscriptions explicitly prohibit automated access, scraping, and redistribution. Using their content in an AI product likely requires a bespoke commercial licence.
- **Cost:** A commercial licence for AI use of proprietary medical content is likely to be expensive — potentially tens of thousands of dollars annually. This needs to be factored into your cost model.
- **Alternative:** The documents mention TGA public documents and PBS data as fallbacks. These are a starting point but are not sufficient for comprehensive OTC counselling guidance. They lack counselling points, interaction severity ratings, and dosing nuances.

**Recommendation:** Before building the RAG pipeline, have a real conversation with AMH and Therapeutic Guidelines Ltd. about commercial API licensing for AI use. If the cost is prohibitive, you need a plan B — potentially partnering with a university that already has institutional access and can provide the content under a research agreement.

## 5. Student Data and the Privacy Act

You'll be collecting:
- Student identity and login credentials
- Performance data (scores, weaknesses, session transcripts)
- Potentially audio recordings (Phase 2)
- Institutional affiliation

Under the Australian Privacy Principles (APPs):
- You need a compliant privacy policy
- Students must consent to data collection
- You must secure the data appropriately
- Cross-border data transfer (if using US-hosted LLM APIs) requires disclosure

If selling to universities, you'll also need to comply with their institutional data governance requirements, which are often stricter than the Privacy Act alone.

**For B2B sales**, universities will ask:
- Where is student data stored?
- Is it encrypted at rest and in transit?
- Can individual student records be deleted on request?
- Is the LLM provider (Anthropic, Google, OpenAI) receiving student data? Under what terms?

These are table-stakes questions for enterprise EdTech sales. You need clear answers before approaching universities.
