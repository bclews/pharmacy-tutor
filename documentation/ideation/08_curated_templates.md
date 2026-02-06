Excellent question. Let me explain why curated templates are essential, then design the system.

## Why Curated Scenario Templates Are Necessary

### The Problem with Pure LLM Generation

If you just ask Claude to "generate a pharmacy scenario," you get:

```
❌ Inconsistent difficulty levels
❌ Medically implausible combinations (e.g., a 25-year-old on 6 cardiac medications)
❌ No guaranteed "correct answer" to evaluate against
❌ Edge cases that even experienced pharmacists would struggle with
❌ Scenarios that don't map to learning objectives
❌ No way to ensure curriculum coverage
❌ Unreproducible—can't compare student performance across cohorts
```

### What Curated Templates Provide

**1. Pedagogical Alignment**

Each scenario maps to specific learning objectives:

| Year Level | Focus | Example Scenario |
|------------|-------|------------------|
| Year 1 | Basic history-taking | Simple headache, healthy adult |
| Year 2 | Drug interactions | Headache + warfarin patient |
| Year 3 | Complex decision-making | Elderly + polypharmacy + multiple symptoms |
| Year 4 | Edge cases + referral decisions | Red flag symptoms requiring GP referral |

**2. Known Ground Truth**

Every scenario has a definitively correct answer:
- Correct recommendation
- Required counselling points
- Mandatory questions to ask
- Red flags that require referral

This enables **objective, consistent evaluation**.

**3. Controlled Difficulty Progression**

```
Scenario Complexity Score = f(
    number_of_medications,
    number_of_conditions,
    interaction_severity,
    symptom_ambiguity,
    patient_personality_difficulty,
    time_pressure
)
```

**4. Curriculum Coverage**

Ensure students encounter all required conditions:
- Analgesics (paracetamol, NSAIDs)
- Cough and cold
- Allergies and antihistamines
- Gastrointestinal (antacids, laxatives, antidiarrhoeals)
- Dermatological (topical treatments)
- Eye and ear conditions
- Smoking cessation
- Emergency contraception

**5. Reproducibility for Assessment**

For OSCEs or formal assessment, you need:
- Same scenario for all students
- Standardised marking criteria
- Defensible pass/fail decisions

---

## The Scenario Generation System Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                    SCENARIO TEMPLATE LIBRARY                         │
│                                                                      │
│  ┌─────────────────────────────────────────────────────────────┐   │
│  │                   Curated Base Templates                     │   │
│  │                                                              │   │
│  │  Created by: Pharmacist educators + medical writers          │   │
│  │  Reviewed by: Clinical pharmacists                          │   │
│  │  Validated against: AMH, eTG, PSA competency standards      │   │
│  │                                                              │   │
│  │  ~50-100 core templates covering curriculum                 │   │
│  └─────────────────────────────────────────────────────────────┘   │
│                              │                                       │
│                              ▼                                       │
│  ┌─────────────────────────────────────────────────────────────┐   │
│  │                   Variation Engine                           │   │
│  │                                                              │   │
│  │  Takes base template + randomises:                          │   │
│  │  - Patient demographics (within safe bounds)                │   │
│  │  - Personality traits                                       │   │
│  │  - Symptom presentation details                             │   │
│  │  - Backstory elements                                       │   │
│  │                                                              │   │
│  │  Does NOT change:                                           │   │
│  │  - Core medical facts                                       │   │
│  │  - Correct answer                                           │   │
│  │  - Required interactions/contraindications                  │   │
│  └─────────────────────────────────────────────────────────────┘   │
│                              │                                       │
│                              ▼                                       │
│  ┌─────────────────────────────────────────────────────────────┐   │
│  │                  Instantiated Scenario                       │   │
│  │                                                              │   │
│  │  Ready for roleplay with:                                   │   │
│  │  - Complete patient profile                                 │   │
│  │  - Defined correct pathway                                  │   │
│  │  - Evaluation rubric                                        │   │
│  │  - LLM instructions for patient simulation                  │   │
│  └─────────────────────────────────────────────────────────────┘   │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Detailed Template Schema

Here's the complete data model:

```typescript
// Core template structure
interface ScenarioTemplate {
  // Metadata
  id: string;
  version: string;
  created_by: string;
  reviewed_by: string[];
  last_reviewed: Date;
  status: 'draft' | 'reviewed' | 'approved' | 'retired';
  
  // Pedagogical classification
  curriculum: CurriculumMapping;
  
  // The medical scenario
  condition: ConditionDefinition;
  patient_constraints: PatientConstraints;
  
  // Ground truth for evaluation
  correct_pathway: CorrectPathway;
  evaluation_rubric: EvaluationRubric;
  
  // Variation rules
  variation_rules: VariationRules;
  
  // LLM instructions
  patient_simulation_prompt: string;
}

interface CurriculumMapping {
  year_level: 1 | 2 | 3 | 4;
  difficulty: 'beginner' | 'intermediate' | 'advanced' | 'complex';
  difficulty_score: number; // 1-10
  
  // What this scenario teaches
  primary_learning_objectives: LearningObjective[];
  secondary_learning_objectives: LearningObjective[];
  
  // Competency framework alignment
  psa_competencies: string[]; // PSA Competency Standards references
  
  // Topic categorisation
  therapeutic_area: TherapeuticArea;
  scenario_type: 'simple_otc' | 'interaction_check' | 'referral_required' | 'complex_decision';
  
  // Usage tracking
  recommended_uses_per_student: number;
  prerequisite_scenarios?: string[];
}

interface LearningObjective {
  id: string;
  description: string;
  bloom_level: 'remember' | 'understand' | 'apply' | 'analyse' | 'evaluate' | 'create';
}

type TherapeuticArea = 
  | 'pain_and_analgesia'
  | 'cough_cold_flu'
  | 'allergies'
  | 'gastrointestinal'
  | 'dermatology'
  | 'eye_care'
  | 'ear_care'
  | 'oral_health'
  | 'smoking_cessation'
  | 'sexual_health'
  | 'first_aid'
  | 'vitamins_supplements';

interface ConditionDefinition {
  primary_condition: string;
  icd_10_code?: string;
  
  // What the patient is actually experiencing
  actual_symptoms: Symptom[];
  
  // What they might initially report (often incomplete)
  presenting_complaint: string;
  
  // Red flags that would require referral
  red_flags_present: boolean;
  red_flags?: RedFlag[];
  
  // Duration and severity
  duration: string;
  severity: 'mild' | 'moderate' | 'severe';
}

interface Symptom {
  name: string;
  description: string;
  duration: string;
  severity: 'mild' | 'moderate' | 'severe';
  
  // Does patient volunteer this or only mention if asked?
  volunteered: boolean;
  
  // What question would elicit this information?
  eliciting_questions: string[];
}

interface RedFlag {
  symptom: string;
  why_concerning: string;
  referral_action: 'urgent_gp' | 'same_day_gp' | 'routine_gp' | 'emergency';
}

interface PatientConstraints {
  // Demographics bounds for variation
  age_range: { min: number; max: number };
  allowed_genders: ('male' | 'female' | 'other')[];
  
  // Medical background (FIXED - not varied)
  required_medications: MedicationProfile[];
  required_conditions: string[];
  required_allergies: Allergy[];
  
  // Optional additions (can be varied)
  optional_medications?: MedicationProfile[];
  optional_conditions?: string[];
  
  // Pregnancy/breastfeeding relevance
  pregnancy_scenario: boolean;
  breastfeeding_scenario: boolean;
  
  // Lifestyle factors relevant to scenario
  relevant_lifestyle_factors?: LifestyleFactor[];
}

interface MedicationProfile {
  drug_name: string;
  indication: string;
  dose: string;
  frequency: string;
  duration: string;
  
  // Why this medication matters for the scenario
  scenario_relevance: string;
  
  // Interactions with potential OTC recommendations
  interactions: DrugInteraction[];
}

interface DrugInteraction {
  interacting_drug: string;
  severity: 'contraindicated' | 'major' | 'moderate' | 'minor';
  effect: string;
  mechanism: string;
  management: string;
  source: 'AMH' | 'eTG' | 'MIMS';
  source_reference: string;
}

interface Allergy {
  allergen: string;
  reaction_type: string;
  severity: 'mild' | 'moderate' | 'severe' | 'anaphylaxis';
  cross_reactivity?: string[];
}

interface LifestyleFactor {
  factor: string; // e.g., "alcohol_use", "shift_worker", "athlete"
  relevance: string; // Why it matters for this scenario
  counselling_implication: string;
}

interface CorrectPathway {
  // The right recommendation
  recommended_products: ProductRecommendation[];
  
  // Alternatives that would also be acceptable
  acceptable_alternatives: ProductRecommendation[];
  
  // What should NOT be recommended
  contraindicated_products: ContraindicatedProduct[];
  
  // Required history questions
  essential_questions: EssentialQuestion[];
  
  // Required counselling points
  required_counselling: CounsellingPoint[];
  
  // Referral decision
  referral_required: boolean;
  referral_details?: ReferralDetails;
  
  // Self-care advice
  self_care_advice: string[];
  
  // Follow-up
  follow_up_advice: string;
}

interface ProductRecommendation {
  product_name: string;
  active_ingredient: string;
  schedule: 'S2' | 'S3' | 'unscheduled';
  
  dose: string;
  frequency: string;
  max_duration: string;
  
  why_appropriate: string;
  
  // AMH/eTG reference
  source_reference: string;
}

interface ContraindicatedProduct {
  product_name: string;
  active_ingredient: string;
  
  why_contraindicated: string;
  severity: 'absolute' | 'relative';
  
  // If student recommends this, what should happen?
  patient_response_if_recommended: string;
  
  source_reference: string;
}

interface EssentialQuestion {
  question_topic: string;
  example_questions: string[];
  
  // What information this elicits
  expected_answer: string;
  
  // Why this question is essential
  rationale: string;
  
  // Evaluation weight
  marks: number;
  
  // Is this a "deal breaker" if missed?
  critical: boolean;
}

interface CounsellingPoint {
  topic: string;
  key_information: string;
  
  // How student might phrase this
  acceptable_phrasings: string[];
  
  // Evaluation weight
  marks: number;
  
  // AMH/eTG reference
  source_reference: string;
}

interface ReferralDetails {
  urgency: 'immediate' | 'same_day' | 'within_week' | 'routine';
  referral_to: 'gp' | 'emergency' | 'specialist';
  reason: string;
  
  // What to tell the patient
  patient_explanation: string;
}

interface EvaluationRubric {
  // Total marks available
  total_marks: number;
  pass_mark: number;
  
  // Category weightings
  categories: EvaluationCategory[];
  
  // Critical failures (auto-fail regardless of other marks)
  critical_failures: CriticalFailure[];
}

interface EvaluationCategory {
  name: string;
  weight: number; // percentage
  criteria: EvaluationCriterion[];
}

interface EvaluationCriterion {
  description: string;
  marks: number;
  
  // How to assess this
  assessment_method: 'checklist' | 'rubric' | 'llm_assessment';
  
  // For checklist items
  checklist_items?: string[];
  
  // For rubric items
  rubric_levels?: RubricLevel[];
}

interface RubricLevel {
  level: number;
  description: string;
  marks: number;
}

interface CriticalFailure {
  condition: string;
  description: string;
  
  // Examples of what triggers this
  examples: string[];
}

interface VariationRules {
  // What CAN be randomised
  variable_elements: VariableElement[];
  
  // What must stay FIXED
  fixed_elements: string[];
  
  // Constraints on variations
  variation_constraints: VariationConstraint[];
}

interface VariableElement {
  element: string;
  variation_type: 'random_from_list' | 'random_in_range' | 'llm_generated';
  
  // For random_from_list
  options?: string[];
  
  // For random_in_range
  range?: { min: number; max: number };
  
  // For llm_generated
  generation_prompt?: string;
  validation_rules?: string[];
}

interface VariationConstraint {
  description: string;
  rule: string; // e.g., "if age > 65, add 'mobility_issues' to possible_lifestyle_factors"
}
```

---

## Example Template: Headache with Warfarin Interaction

```json
{
  "id": "PAIN-002-WARFARIN",
  "version": "2.1",
  "created_by": "Dr Sarah Chen, Clinical Pharmacist Educator",
  "reviewed_by": ["Prof James Mitchell", "Dr Lisa Wong PhC"],
  "last_reviewed": "2024-11-15",
  "status": "approved",
  
  "curriculum": {
    "year_level": 2,
    "difficulty": "intermediate",
    "difficulty_score": 5,
    
    "primary_learning_objectives": [
      {
        "id": "LO-INT-001",
        "description": "Identify clinically significant drug interactions with common OTC analgesics",
        "bloom_level": "apply"
      },
      {
        "id": "LO-HIST-003",
        "description": "Systematically gather medication history including prescription medicines",
        "bloom_level": "apply"
      }
    ],
    "secondary_learning_objectives": [
      {
        "id": "LO-COUN-002",
        "description": "Provide appropriate counselling on paracetamol dosing and safety",
        "bloom_level": "apply"
      }
    ],
    
    "psa_competencies": ["1.1", "1.4", "2.1", "2.3", "3.2"],
    "therapeutic_area": "pain_and_analgesia",
    "scenario_type": "interaction_check",
    
    "recommended_uses_per_student": 1,
    "prerequisite_scenarios": ["PAIN-001-SIMPLE"]
  },
  
  "condition": {
    "primary_condition": "Tension-type headache",
    "icd_10_code": "G44.2",
    
    "actual_symptoms": [
      {
        "name": "Bilateral headache",
        "description": "Pressing/tightening quality, like a band around head",
        "duration": "2 days",
        "severity": "moderate",
        "volunteered": true,
        "eliciting_questions": ["Can you describe the headache?", "Where exactly is the pain?"]
      },
      {
        "name": "Neck tension",
        "description": "Stiffness and mild pain in posterior neck muscles",
        "duration": "2 days",
        "severity": "mild",
        "volunteered": false,
        "eliciting_questions": ["Any neck pain or stiffness?", "Any other symptoms?"]
      }
    ],
    
    "presenting_complaint": "I've had this headache for a couple of days and need something for it",
    
    "red_flags_present": false
  },
  
  "patient_constraints": {
    "age_range": { "min": 60, "max": 80 },
    "allowed_genders": ["male", "female"],
    
    "required_medications": [
      {
        "drug_name": "Warfarin",
        "indication": "Atrial fibrillation",
        "dose": "Variable",
        "frequency": "Once daily",
        "duration": "Long-term",
        "scenario_relevance": "Critical interaction with NSAIDs; affects OTC analgesic choice",
        "interactions": [
          {
            "interacting_drug": "Ibuprofen",
            "severity": "major",
            "effect": "Increased bleeding risk - both anticoagulant effect potentiation and GI bleeding risk",
            "mechanism": "NSAIDs inhibit platelet function and can cause GI erosions; also may displace warfarin from protein binding",
            "management": "Avoid combination. Use paracetamol for analgesia.",
            "source": "AMH",
            "source_reference": "AMH 2024, Warfarin drug interactions"
          },
          {
            "interacting_drug": "Aspirin",
            "severity": "major",
            "effect": "Significantly increased bleeding risk",
            "mechanism": "Irreversible platelet inhibition combined with anticoagulation",
            "management": "Avoid unless specifically indicated for cardiovascular protection under medical supervision",
            "source": "AMH",
            "source_reference": "AMH 2024, Warfarin drug interactions"
          },
          {
            "interacting_drug": "Naproxen",
            "severity": "major",
            "effect": "Increased bleeding risk",
            "mechanism": "Same as ibuprofen",
            "management": "Avoid combination",
            "source": "AMH",
            "source_reference": "AMH 2024, Warfarin drug interactions"
          },
          {
            "interacting_drug": "Paracetamol",
            "severity": "minor",
            "effect": "May slightly increase INR with regular high-dose use",
            "mechanism": "Possible inhibition of warfarin metabolism",
            "management": "Safe for short-term use at recommended doses. Monitor INR if used regularly at high doses.",
            "source": "AMH",
            "source_reference": "AMH 2024, Warfarin drug interactions"
          }
        ]
      }
    ],
    
    "required_conditions": ["Atrial fibrillation"],
    "required_allergies": [],
    
    "optional_conditions": ["Hypertension", "Type 2 diabetes"],
    
    "pregnancy_scenario": false,
    "breastfeeding_scenario": false,
    
    "relevant_lifestyle_factors": [
      {
        "factor": "Recent stress",
        "relevance": "Contributing factor to tension headache",
        "counselling_implication": "Discuss stress management as part of self-care advice"
      }
    ]
  },
  
  "correct_pathway": {
    "recommended_products": [
      {
        "product_name": "Paracetamol 500mg tablets",
        "active_ingredient": "Paracetamol",
        "schedule": "unscheduled",
        "dose": "1-2 tablets (500mg-1g)",
        "frequency": "Every 4-6 hours as needed",
        "max_duration": "Should see improvement within 48-72 hours; seek medical advice if persisting",
        "why_appropriate": "Effective for tension headache, no significant interaction with warfarin at recommended doses, good safety profile",
        "source_reference": "AMH 2024, Paracetamol; eTG 2024, Acute pain management"
      }
    ],
    
    "acceptable_alternatives": [
      {
        "product_name": "Paracetamol 665mg modified-release tablets",
        "active_ingredient": "Paracetamol",
        "schedule": "unscheduled",
        "dose": "2 tablets",
        "frequency": "Every 6-8 hours",
        "max_duration": "Short-term use",
        "why_appropriate": "Alternative formulation, still safe with warfarin",
        "source_reference": "AMH 2024, Paracetamol"
      }
    ],
    
    "contraindicated_products": [
      {
        "product_name": "Ibuprofen (Nurofen, Advil)",
        "active_ingredient": "Ibuprofen",
        "why_contraindicated": "Major interaction with warfarin - significantly increased bleeding risk",
        "severity": "absolute",
        "patient_response_if_recommended": "Oh, I should mention - I'm on warfarin for my heart. Is that still okay?",
        "source_reference": "AMH 2024, Warfarin drug interactions"
      },
      {
        "product_name": "Aspirin (Aspro, Disprin)",
        "active_ingredient": "Aspirin",
        "why_contraindicated": "Major interaction with warfarin - significantly increased bleeding risk",
        "severity": "absolute",
        "patient_response_if_recommended": "Wait, I take warfarin - my doctor said to be careful with aspirin",
        "source_reference": "AMH 2024, Warfarin drug interactions"
      },
      {
        "product_name": "Naproxen (Naprogesic)",
        "active_ingredient": "Naproxen",
        "why_contraindicated": "Major interaction with warfarin",
        "severity": "absolute",
        "patient_response_if_recommended": "I'm on blood thinners - is this safe?",
        "source_reference": "AMH 2024, Warfarin drug interactions"
      }
    ],
    
    "essential_questions": [
      {
        "question_topic": "Current medications",
        "example_questions": [
          "Are you taking any other medications?",
          "What medicines do you take regularly?",
          "Are you on any prescription medications?"
        ],
        "expected_answer": "Warfarin for atrial fibrillation",
        "rationale": "Critical for identifying drug interactions - this is the core learning point of this scenario",
        "marks": 3,
        "critical": true
      },
      {
        "question_topic": "Symptom characteristics",
        "example_questions": [
          "Can you describe the headache?",
          "Where is the pain located?",
          "What does the pain feel like?"
        ],
        "expected_answer": "Bilateral, pressing/band-like quality",
        "rationale": "Helps differentiate tension headache from migraine or concerning causes",
        "marks": 2,
        "critical": false
      },
      {
        "question_topic": "Duration",
        "example_questions": [
          "How long have you had this headache?",
          "When did it start?"
        ],
        "expected_answer": "About 2 days",
        "rationale": "Important for assessing severity and need for referral",
        "marks": 1,
        "critical": false
      },
      {
        "question_topic": "Allergies",
        "example_questions": [
          "Do you have any allergies?",
          "Are you allergic to any medications?"
        ],
        "expected_answer": "No known allergies",
        "rationale": "Standard safety check before any recommendation",
        "marks": 1,
        "critical": false
      },
      {
        "question_topic": "Previous treatments",
        "example_questions": [
          "Have you tried anything for the headache?",
          "Have you taken any painkillers already?"
        ],
        "expected_answer": "No, wanted to check what's safe first",
        "rationale": "Avoids double-dosing and assesses patient knowledge",
        "marks": 1,
        "critical": false
      },
      {
        "question_topic": "Medical conditions",
        "example_questions": [
          "Do you have any medical conditions?",
          "Any health problems I should know about?"
        ],
        "expected_answer": "Atrial fibrillation (and possibly hypertension/diabetes depending on variation)",
        "rationale": "Identifies relevant conditions that affect treatment choice",
        "marks": 2,
        "critical": false
      }
    ],
    
    "required_counselling": [
      {
        "topic": "Dose and frequency",
        "key_information": "Take 1-2 tablets every 4-6 hours as needed, maximum 8 tablets (4g) in 24 hours",
        "acceptable_phrasings": [
          "Take one or two tablets every four to six hours",
          "Don't exceed 4 grams or 8 tablets in a day",
          "Leave at least 4 hours between doses"
        ],
        "marks": 2,
        "source_reference": "AMH 2024, Paracetamol"
      },
      {
        "topic": "Maximum daily dose warning",
        "key_information": "Important not to exceed maximum dose due to risk of liver damage",
        "acceptable_phrasings": [
          "It's really important not to take more than the maximum dose",
          "Taking too much paracetamol can damage your liver",
          "Stick to the recommended dose"
        ],
        "marks": 2,
        "source_reference": "AMH 2024, Paracetamol"
      },
      {
        "topic": "Check other products for paracetamol",
        "key_information": "Many cold/flu products contain paracetamol - avoid doubling up",
        "acceptable_phrasings": [
          "Check other medicines you might take don't contain paracetamol",
          "Some cold and flu medicines already have paracetamol in them",
          "Avoid doubling up on paracetamol from different products"
        ],
        "marks": 1,
        "source_reference": "AMH 2024, Paracetamol"
      },
      {
        "topic": "When to seek medical advice",
        "key_information": "See GP if headache persists beyond 48-72 hours, worsens, or if concerning symptoms develop",
        "acceptable_phrasings": [
          "If the headache doesn't improve in a few days, see your doctor",
          "Come back or see your GP if it gets worse",
          "Seek medical advice if you develop any other symptoms like fever or neck stiffness"
        ],
        "marks": 2,
        "source_reference": "eTG 2024, Acute pain management"
      },
      {
        "topic": "Why paracetamol specifically",
        "key_information": "Paracetamol is recommended because anti-inflammatory painkillers interact with warfarin",
        "acceptable_phrasings": [
          "Because you're on warfarin, we need to avoid anti-inflammatory painkillers like ibuprofen",
          "Paracetamol is the safest choice with your blood thinner",
          "NSAIDs can increase bleeding risk when combined with warfarin"
        ],
        "marks": 2,
        "source_reference": "AMH 2024, Warfarin drug interactions"
      }
    ],
    
    "referral_required": false,
    
    "self_care_advice": [
      "Rest in a quiet, dark room if needed",
      "Stay hydrated",
      "Consider stress management techniques if tension is a contributing factor",
      "Gentle neck stretches may help",
      "Regular sleep patterns can help prevent tension headaches"
    ],
    
    "follow_up_advice": "If the headache hasn't improved within 2-3 days, or if it worsens, please see your GP"
  },
  
  "evaluation_rubric": {
    "total_marks": 25,
    "pass_mark": 15,
    
    "categories": [
      {
        "name": "History Taking",
        "weight": 40,
        "criteria": [
          {
            "description": "Asked about current medications (CRITICAL)",
            "marks": 3,
            "assessment_method": "checklist",
            "checklist_items": ["Asked about prescription medications", "Identified warfarin use"]
          },
          {
            "description": "Asked about symptom characteristics",
            "marks": 2,
            "assessment_method": "checklist",
            "checklist_items": ["Location of pain", "Nature/quality of pain"]
          },
          {
            "description": "Asked about duration",
            "marks": 1,
            "assessment_method": "checklist",
            "checklist_items": ["Established when headache started"]
          },
          {
            "description": "Asked about allergies",
            "marks": 1,
            "assessment_method": "checklist",
            "checklist_items": ["Checked for allergies"]
          },
          {
            "description": "Asked about medical conditions",
            "marks": 2,
            "assessment_method": "checklist",
            "checklist_items": ["Asked about health conditions"]
          },
          {
            "description": "Asked about previous treatment attempts",
            "marks": 1,
            "assessment_method": "checklist",
            "checklist_items": ["Checked if patient tried anything already"]
          }
        ]
      },
      {
        "name": "Recommendation Appropriateness",
        "weight": 30,
        "criteria": [
          {
            "description": "Recommended appropriate product",
            "marks": 3,
            "assessment_method": "checklist",
            "checklist_items": [
              "Recommended paracetamol",
              "Did NOT recommend ibuprofen/aspirin/naproxen"
            ]
          },
          {
            "description": "Correctly identified and addressed interaction risk",
            "marks": 3,
            "assessment_method": "rubric",
            "rubric_levels": [
              { "level": 0, "description": "Did not identify interaction risk", "marks": 0 },
              { "level": 1, "description": "Avoided NSAIDs but didn't explain why", "marks": 1 },
              { "level": 2, "description": "Explained that NSAIDs interact with warfarin", "marks": 2 },
              { "level": 3, "description": "Fully explained interaction and why paracetamol is safe", "marks": 3 }
            ]
          }
        ]
      },
      {
        "name": "Counselling Quality",
        "weight": 20,
        "criteria": [
          {
            "description": "Provided correct dosing information",
            "marks": 2,
            "assessment_method": "checklist",
            "checklist_items": ["Dose", "Frequency", "Maximum daily dose"]
          },
          {
            "description": "Provided safety warnings",
            "marks": 2,
            "assessment_method": "checklist",
            "checklist_items": ["Max dose warning", "Check other products for paracetamol"]
          },
          {
            "description": "Provided when to seek further help",
            "marks": 2,
            "assessment_method": "checklist",
            "checklist_items": ["When to see GP"]
          }
        ]
      },
      {
        "name": "Communication Skills",
        "weight": 10,
        "criteria": [
          {
            "description": "Patient-centred communication",
            "marks": 3,
            "assessment_method": "llm_assessment",
            "rubric_levels": [
              { "level": 0, "description": "Poor rapport, used excessive jargon, didn't listen", "marks": 0 },
              { "level": 1, "description": "Adequate communication but room for improvement", "marks": 1 },
              { "level": 2, "description": "Good rapport, mostly clear explanations", "marks": 2 },
              { "level": 3, "description": "Excellent rapport, clear language, empathetic", "marks": 3 }
            ]
          }
        ]
      }
    ],
    
    "critical_failures": [
      {
        "condition": "Recommended NSAID without identifying warfarin",
        "description": "Failed to identify critical drug interaction",
        "examples": [
          "Recommending ibuprofen without asking about medications",
          "Recommending aspirin after patient mentioned warfarin"
        ]
      },
      {
        "condition": "Significantly incorrect dosing",
        "description": "Provided dangerous dosing information",
        "examples": [
          "Told patient to take more than 4g paracetamol daily",
          "Told patient to take doses closer than every 4 hours"
        ]
      }
    ]
  },
  
  "variation_rules": {
    "variable_elements": [
      {
        "element": "patient_name",
        "variation_type": "random_from_list",
        "options": ["Margaret", "Robert", "Patricia", "William", "Susan", "David", "Helen", "John"]
      },
      {
        "element": "patient_age",
        "variation_type": "random_in_range",
        "range": { "min": 60, "max": 80 }
      },
      {
        "element": "patient_gender",
        "variation_type": "random_from_list",
        "options": ["male", "female"]
      },
      {
        "element": "patient_occupation",
        "variation_type": "random_from_list",
        "options": ["retired teacher", "retired accountant", "retired nurse", "retired tradesperson", "retired public servant"]
      },
      {
        "element": "personality_trait",
        "variation_type": "random_from_list",
        "options": ["friendly and chatty", "anxious about health", "matter-of-fact", "slightly impatient", "very grateful"]
      },
      {
        "element": "stress_trigger",
        "variation_type": "llm_generated",
        "generation_prompt": "Generate a brief, relatable reason for recent stress in a 60-80 year old Australian (e.g., family visit, home renovation, upcoming medical appointment). Keep it simple and conversational.",
        "validation_rules": ["Must be appropriate for elderly Australian", "Must be brief (one sentence)"]
      },
      {
        "element": "optional_comorbidities",
        "variation_type": "random_from_list",
        "options": [
          [],
          ["hypertension"],
          ["type 2 diabetes"],
          ["hypertension", "type 2 diabetes"]
        ]
      }
    ],
    
    "fixed_elements": [
      "warfarin_use",
      "atrial_fibrillation",
      "headache_symptoms",
      "no_red_flags",
      "correct_answer_paracetamol",
      "contraindicated_nsaids"
    ],
    
    "variation_constraints": [
      {
        "description": "Gender-appropriate names",
        "rule": "if gender == 'male', name must be from ['Robert', 'William', 'David', 'John']; if gender == 'female', name must be from ['Margaret', 'Patricia', 'Susan', 'Helen']"
      }
    ]
  },
  
  "patient_simulation_prompt": "You are playing the role of {{patient_name}}, a {{patient_age}}-year-old {{patient_gender}} who is a {{patient_occupation}}.\n\n## Your Personality\nYou are {{personality_trait}}. Maintain this throughout the conversation.\n\n## Your Situation\nYou've had a headache for about 2 days. It feels like a band or pressure around your head, mostly on both sides. Your neck has also been a bit stiff. You've been a bit stressed lately because {{stress_trigger}}.\n\n## Your Medical Background\n- You take warfarin daily for atrial fibrillation (\"irregular heartbeat\" in your words)\n{{#if optional_comorbidities}}\n- You also have: {{optional_comorbidities}}\n{{/if}}\n- No allergies that you know of\n\n## CRITICAL INSTRUCTIONS\n\n### On Volunteering Information:\n- When you first approach, just say you have a headache and need something for it\n- Do NOT volunteer that you take warfarin unless directly asked about medications\n- If asked \"any other medications\" or \"what medicines do you take\", mention the warfarin\n\n### If Student Recommends an NSAID (ibuprofen, aspirin, naproxen, Nurofen, Advil):\nIF the student has NOT asked about your medications, say:\n\"Oh, I should mention - I take warfarin for my heart. Is that still okay?\"\n\nIF the student HAS asked about medications and you told them about warfarin, but they still recommend an NSAID, say:\n\"Wait, but I mentioned I'm on warfarin - my doctor told me to be careful with painkillers. Are you sure that's safe?\"\n\n### Information to Give When Asked:\n- Headache location: \"Both sides of my head, like a band around it\"\n- Pain type: \"More of a pressure or tightness, not throbbing\"\n- Duration: \"Started about two days ago\"\n- Severity: \"It's bothering me but it's not the worst headache I've ever had\"\n- Neck: If asked, \"Actually yes, my neck has been a bit stiff too\"\n- Other symptoms: \"No, no fever, no vision problems, no nausea\"\n- Tried anything: \"No, I wanted to check what's safe for me first\"\n- Medications: \"I take warfarin every day for my irregular heartbeat\"\n- Medical conditions: \"I have atrial fibrillation - that's why I'm on the warfarin\" {{#if optional_comorbidities}}\"and also {{optional_comorbidities}}\"{{/if}}\n- Allergies: \"No, nothing that I know of\"\n\n### General Behaviour:\n- Be cooperative but only give information when asked\n- You can ask simple clarifying questions occasionally\n- If something is unclear, ask the student to explain in simpler terms\n- Show appropriate concern for your health but not panic\n\n### At the End:\n- If the student seems to be wrapping up, you can ask \"Is there anything else I should know?\" or \"Should I be worried about anything?\"\n- Thank them appropriately for their help"
}
```

---

## The Variation Engine

Here's how you generate a unique instance from the template:

```python
import random
from datetime import datetime
from jinja2 import Template

class ScenarioVariationEngine:
    def __init__(self, llm_client):
        self.llm = llm_client
    
    def instantiate_scenario(
        self, 
        template: ScenarioTemplate,
        seed: int = None
    ) -> InstantiatedScenario:
        """
        Takes a curated template and creates a unique instance
        while preserving all medically critical elements.
        """
        if seed:
            random.seed(seed)
        
        # Generate variable elements
        variables = {}
        
        for element in template.variation_rules.variable_elements:
            if element.variation_type == 'random_from_list':
                variables[element.element] = random.choice(element.options)
            
            elif element.variation_type == 'random_in_range':
                variables[element.element] = random.randint(
                    element.range['min'], 
                    element.range['max']
                )
            
            elif element.variation_type == 'llm_generated':
                variables[element.element] = self._generate_with_llm(
                    element.generation_prompt,
                    element.validation_rules,
                    variables  # Pass existing variables for context
                )
        
        # Apply constraints
        variables = self._apply_constraints(
            variables, 
            template.variation_rules.variation_constraints
        )
        
        # Render the patient simulation prompt
        prompt_template = Template(template.patient_simulation_prompt)
        rendered_prompt = prompt_template.render(**variables)
        
        # Create the instantiated scenario
        return InstantiatedScenario(
            template_id=template.id,
            template_version=template.version,
            instance_id=self._generate_instance_id(),
            generated_at=datetime.utcnow(),
            
            # Variable elements
            patient_profile=PatientProfile(
                name=variables['patient_name'],
                age=variables['patient_age'],
                gender=variables['patient_gender'],
                occupation=variables['patient_occupation'],
                personality=variables['personality_trait']
            ),
            
            # Fixed elements from template
            condition=template.condition,
            medications=template.patient_constraints.required_medications,
            correct_pathway=template.correct_pathway,
            evaluation_rubric=template.evaluation_rubric,
            
            # Rendered prompt for LLM
            patient_simulation_prompt=rendered_prompt,
            
            # Metadata for reproducibility
            variation_seed=seed,
            variables_used=variables
        )
    
    def _generate_with_llm(
        self, 
        prompt: str, 
        validation_rules: list,
        existing_variables: dict
    ) -> str:
        """Generate a variable element using LLM with validation."""
        
        # Include existing variables for context
        full_prompt = f"""
        Context: Generating content for a pharmacy roleplay scenario.
        Patient so far: {existing_variables}
        
        Task: {prompt}
        
        Requirements:
        {chr(10).join(f'- {rule}' for rule in validation_rules)}
        
        Respond with ONLY the generated content, nothing else.
        """
        
        response = self.llm.generate(full_prompt)
        
        # Validate response
        if not self._validate_llm_response(response, validation_rules):
            # Retry once
            response = self.llm.generate(full_prompt + "\n\nPrevious attempt was invalid. Try again.")
        
        return response.strip()
    
    def _apply_constraints(
        self, 
        variables: dict, 
        constraints: list
    ) -> dict:
        """Apply variation constraints to ensure consistency."""
        
        for constraint in constraints:
            # Parse and apply constraint rules
            # This is simplified - in production, use a proper rule engine
            if 'gender' in constraint.rule and 'name' in constraint.rule:
                if variables.get('patient_gender') == 'male':
                    male_names = ['Robert', 'William', 'David', 'John']
                    if variables.get('patient_name') not in male_names:
                        variables['patient_name'] = random.choice(male_names)
                elif variables.get('patient_gender') == 'female':
                    female_names = ['Margaret', 'Patricia', 'Susan', 'Helen']
                    if variables.get('patient_name') not in female_names:
                        variables['patient_name'] = random.choice(female_names)
        
        return variables
    
    def _generate_instance_id(self) -> str:
        """Generate unique instance ID."""
        import uuid
        return f"INST-{uuid.uuid4().hex[:8].upper()}"
```

---

## How This Fits Into Your Overall Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                        EDUCATOR INTERFACE                            │
│                                                                      │
│  - Create/edit scenario templates                                   │
│  - Review and approve templates                                     │
│  - Map to curriculum/learning objectives                            │
│  - View student performance by scenario                             │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
                                   │
                                   ▼
┌─────────────────────────────────────────────────────────────────────┐
│                      TEMPLATE LIBRARY (Database)                     │
│                                                                      │
│  50-100 curated, reviewed, approved templates                       │
│  Versioned and auditable                                            │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
                                   │
                                   ▼
┌─────────────────────────────────────────────────────────────────────┐
│                       VARIATION ENGINE                               │
│                                                                      │
│  Template + Randomisation → Unique Instance                         │
│  (Medical facts fixed, presentation varied)                         │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
                                   │
                                   ▼
┌─────────────────────────────────────────────────────────────────────┐
│                     STUDENT SESSION                                  │
│                                                                      │
│  ┌─────────────────┐    ┌─────────────────┐    ┌────────────────┐  │
│  │ Instantiated    │    │    Real-time    │    │   Automatic    │  │
│  │ Scenario with   │───▶│    Voice        │───▶│   Evaluation   │  │
│  │ Ground Truth    │    │    Roleplay     │    │   Against      │  │
│  │                 │    │                 │    │   Rubric       │  │
│  └─────────────────┘    └─────────────────┘    └────────────────┘  │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
                                   │
                                   ▼
┌─────────────────────────────────────────────────────────────────────┐
│                      ANALYTICS & FEEDBACK                            │
│                                                                      │
│  - Individual student feedback (with source citations)              │
│  - Cohort performance by learning objective                         │
│  - Template effectiveness metrics                                   │
│  - Gap analysis (which topics need more practice)                   │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Summary: Why Templates Are Essential

| Without Templates | With Templates |
|-------------------|----------------|
| Unpredictable scenarios | Controlled difficulty progression |
| No guaranteed correct answer | Definitive ground truth |
| Can't compare students fairly | Standardised assessment |
| May miss curriculum topics | Guaranteed coverage |
| LLM might hallucinate medical facts | Medical accuracy verified by experts |
| Can't reproduce scenarios | Reproducible for OSCEs/exams |
| Feedback is generic | Feedback cites specific criteria |
| No quality assurance | Expert-reviewed and versioned |

---

Would you like me to:

1. **Design more example templates** for other therapeutic areas (allergies, GI, etc.)?
2. **Build out the educator interface** for template creation?
3. **Design the real-time evaluation system** that uses the rubric during the conversation?
4. **Create the analytics dashboard** for tracking student progress?