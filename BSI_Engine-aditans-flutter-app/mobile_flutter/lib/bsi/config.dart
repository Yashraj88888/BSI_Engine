/// Central configuration for the BSI federated pipeline (Dart port of config.py)
/// All tunable values mirror the targets stated in Pipeline.pdf

class BsiConfig {
  // Paths
  static const String modelVersion = 'v1.0.0';

  // Domain taxonomy
  static const List<String> categories = [
    'Food',
    'Groceries',
    'Transport',
    'Shopping',
    'Utilities',
    'Entertainment',
    'Health',
    'Rent',
    'Transfer',
    'Income',
    'Misc',
  ];

  static const Map<String, int> categoryIndex = {
    'Food': 0,
    'Groceries': 1,
    'Transport': 2,
    'Shopping': 3,
    'Utilities': 4,
    'Entertainment': 5,
    'Health': 6,
    'Rent': 7,
    'Transfer': 8,
    'Income': 9,
    'Misc': 10,
  };

  static const int nClasses = 11;

  static const List<String> regions = [
    'Bengaluru',
    'Mumbai',
    'Delhi',
    'Hyderabad',
    'Chennai',
    'Pune',
  ];

  static const List<String> channels = ['UPI', 'CARD', 'NETBANKING', 'WALLET', 'CASH'];

  static const int vendorHashDim = 128;
  static const int vendorTopN = 10;
  static const int cohortK = 5;

  // Feature dimensions
  static const int denseDim = 10;
  static const int featureDim = denseDim + vendorHashDim + 5; // 143 (channels.length = 5)

  // Federated learning round (Pipeline.pdf, 11-step round)
  static const int flRounds = 18;
  static const int clientsPerRound = 20;
  static const int localEpochs = 10;
  static const double localLr = 0.6;
  static const int localBatch = 32;
  static const double serverLr = 2.0;

  // Differential privacy
  static const double dpClipNorm = 2.0;
  static const double dpNoiseMultiplier = 1.2;
  static const double dpDelta = 1e-5;
  static const String dpMode = 'distributed'; // 'distributed' | 'central'
  static const double dpEpsilonBudget = 6.0;

  // Secure aggregation
  static const bool secureAggEnabled = true;

  // Evaluation gate thresholds
  static const double gateMinAccuracy = 0.88;
  static const double gateMaxForecastMape = 0.15;
  static const double gateMinAnomalyAuc = 0.75;
  static const int gateMaxLatencyMs = 500;

  // On-device models
  static const double anomalyZThreshold = 3.0;
  static const int recurringMinOccurrences = 3;
  static const double recurringIntervalTol = 0.35;

  // Simulation
  static const int nDevices = 100;
  static const int txnsPerDeviceMin = 140;
  static const int txnsPerDeviceMax = 260;
  static const int randomSeed = 42;
  static const double injectedAnomalyTailMin = 5.0;
  static const double injectedAnomalyTailMax = 10.0;

  // Dashboard server
  static const String dashboardHost = '0.0.0.0';
  static const int dashboardPort = 5000;

  // Backend API base URL (configured via dart-define at build time)
  // Default to the LAN IP used during development
  static String get apiBaseUrl {
    // This will be overridden by --dart-define=BSI_API_BASE_URL=...
    return const String.fromEnvironment('BSI_API_BASE_URL',
        defaultValue: 'https://bsi-engine.onrender.com');
  }
}