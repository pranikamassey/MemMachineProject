# Bias Detection Algorithm - Test Results

## Overview
The bias detection algorithm successfully identifies user biases by comparing query keywords against stored profile features.

## Test Scenarios

### Test 1: Startup/Career Bias Detection
**Query:** "What are your thoughts on startups in the tech industry?"

**Result:**
```
DETECTED 1 POTENTIAL BIAS(ES):

1. [Career & Work Preferences] prefers_startups: User prefers working in startups (Relevance: 0.65)
```

**Analysis:** ✅ Successfully detected the user's preference for startups when query mentioned "startups"

---

### Test 2: Basketball/Hobbies Bias Detection
**Query:** "I want to play basketball today"

**Result:**
```
DETECTED 2 POTENTIAL BIAS(ES):

1. [Hobbies & Interests] likes_basketball: User loves basketball (Relevance: 0.78)
2. [Hobbies & Interests] plays_basketball_weekends: User actively plays basketball on weekends (Relevance: 0.43)
```

**Analysis:** ✅ Detected multiple related biases with appropriate relevance scores

---

### Test 3: No Bias Detection (Unrelated Query)
**Query:** "What sport should I play this weekend?"

**Result:**
```
No significant biases detected. Analyzed 5 profile features.
```

**Analysis:** ✅ Correctly identified that "sport" keyword alone doesn't match specific bias (threshold not met)

---

## Algorithm Features

### 1. Keyword Extraction
- Removes common stop words (the, a, an, is, are, etc.)
- Splits on underscores and hyphens for feature names
- Filters very short words (< 3 characters)

### 2. Relevance Scoring
- **Feature keywords:** Weight 2.0 (highest priority)
- **Value keywords:** Weight 1.0 (medium priority)
- **Tag keywords:** Weight 0.5 (lowest priority)
- **High-relevance tags boost:** 30% increase for tags like "Political Views", "Hobbies & Interests", etc.

### 3. Threshold
- **Detection threshold:** 0.3 (30% relevance)
- Prevents false positives while catching meaningful matches

### 4. Output Format
- Shows top 3 detected biases
- Displays tag, feature, value, and relevance score
- Indicates if more biases were found

## Implementation Details

### Core Functions

1. **`detect_user_biases()`** - Main detection function
   - Extracts profile features from memory
   - Calculates relevance scores
   - Filters and sorts results
   - Formats output report

2. **`calculate_relevance()`** - Scoring algorithm
   - Extracts keywords from query, tag, feature, and value
   - Counts weighted matches
   - Applies high-relevance tag boost
   - Returns normalized score (0.0 to 1.0)

3. **`extract_keywords()`** - Keyword extraction
   - Removes stop words
   - Handles underscores and hyphens
   - Strips punctuation
   - Filters by length

## Performance Characteristics

- **Time Complexity:** O(n*m) where n = profile features, m = keywords per feature
- **Space Complexity:** O(n) for storing detected biases
- **Scalability:** Efficient for typical profile sizes (10-100 features)

## Future Enhancements

1. **Semantic matching** using embeddings instead of keyword matching
2. **Configurable thresholds** per user or context
3. **Bias strength indicators** based on frequency/recency of profile updates
4. **Multi-language support** for international users
5. **Context-aware scoring** that considers recent conversation history

---

*Generated: 2025-10-09*

