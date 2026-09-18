/// BSI Core Constants
/// Re-exports from BsiConfig and adds production-specific values.
///
/// Import this from the clean-architecture layers instead of reaching
/// into `bsi/config.dart` directly.

import '../bsi/config.dart';

// ── Domain Taxonomy ───────────────────────────────────────────────
const List<String> kCategories = BsiConfig.categories;
const Map<String, int> kCategoryIndex = BsiConfig.categoryIndex;
const int kNClasses = BsiConfig.nClasses;
const List<String> kChannels = BsiConfig.channels;
const List<String> kRegions = BsiConfig.regions;

// ── Feature Dimensions ────────────────────────────────────────────
const int kDenseDim = 10;
const int kVendorHashDim = BsiConfig.vendorHashDim; // 128
const int kFeatureDim = BsiConfig.featureDim; // 143
const int kNParams = kFeatureDim * kNClasses + kNClasses; // 1,584

// ── Federated Learning ────────────────────────────────────────────
const int kLocalEpochs = BsiConfig.localEpochs; // 10
const double kLocalLr = BsiConfig.localLr; // 0.6
const int kLocalBatch = BsiConfig.localBatch; // 32

// ── Differential Privacy ──────────────────────────────────────────
const double kDpClipNorm = BsiConfig.dpClipNorm; // 2.0
const double kDpNoiseMultiplier = BsiConfig.dpNoiseMultiplier; // 1.2
const double kDpDelta = BsiConfig.dpDelta; // 1e-5
const double kDpEpsilonBudget = BsiConfig.dpEpsilonBudget; // 6.0

// ── Evaluation Gates ──────────────────────────────────────────────
const double kGateMinAccuracy = BsiConfig.gateMinAccuracy; // 0.88
const double kGateMaxForecastMape = BsiConfig.gateMaxForecastMape; // 0.15
const double kGateMinAnomalyAuc = BsiConfig.gateMinAnomalyAuc; // 0.75

// ── Anomaly / Insights ────────────────────────────────────────────
const double kAnomalyZThreshold = BsiConfig.anomalyZThreshold; // 3.0
const int kRecurringMinOccurrences = BsiConfig.recurringMinOccurrences; // 3

// ── App Metadata ──────────────────────────────────────────────────
const String kAppVersion = '1.0.0';
const String kModelVersion = BsiConfig.modelVersion;
