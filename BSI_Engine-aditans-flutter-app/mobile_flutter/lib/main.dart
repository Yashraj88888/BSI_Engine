import 'dart:math';
import 'package:flutter/material.dart';
import 'package:hive_flutter/hive_flutter.dart';
import 'package:path_provider/path_provider.dart';
import 'package:permission_handler/permission_handler.dart';
import 'bsi.dart';
import 'models.dart';
import 'models/sms_model.dart';
import 'services/hive_encryption_service.dart';
import 'services/sms_dedup_service.dart';
import 'services/power_scheduler_service.dart';
import 'sms_parser.dart';
import 'sms_service.dart';
import 'ui/diagnostics_screen.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  final dir = await getApplicationDocumentsDirectory();
  await Hive.initFlutter(dir.path);
  Hive.registerAdapter(SmsModelAdapter());
  await HiveEncryptionService.ensureEncryptedSmsBoxOpen();
  // remove any pre-existing duplicates from earlier runs
  try {
    final box = Hive.box<SmsModel>(HiveEncryptionService.smsBoxName);
    await SmsDedupService.removeExistingDuplicates(box);
  } catch (_) {}
  runApp(const BsiApp());
}

class BsiApp extends StatelessWidget {
  const BsiApp({super.key});
  @override
  Widget build(BuildContext context) => MaterialApp(
        title: 'BSI Wallet',
        debugShowCheckedModeBanner: false,
        theme: ThemeData(
          useMaterial3: true,
          colorScheme: ColorScheme.fromSeed(
            seedColor: const Color(0xff5b5ce2),
            brightness: Brightness.light,
          ),
          scaffoldBackgroundColor: const Color(0xfff7f7fb),
          cardTheme: const CardThemeData(
            elevation: 0,
            color: Colors.white,
            margin: EdgeInsets.zero,
            shape: RoundedRectangleBorder(
              borderRadius: BorderRadius.all(Radius.circular(24)),
            ),
          ),
          navigationBarTheme: const NavigationBarThemeData(
            height: 74,
            indicatorColor: Color(0xffe7e7ff),
            labelTextStyle: WidgetStatePropertyAll(
              TextStyle(fontWeight: FontWeight.w700, fontSize: 12),
            ),
          ),
        ),
        home: const SmsAccessGate(),
      );
}

/// CashTrack-inspired first-run flow.  It explains the privacy boundary before
/// Android shows its SMS prompt, then imports bank messages only after consent.
class SmsAccessGate extends StatefulWidget {
  const SmsAccessGate({super.key});

  @override
  State<SmsAccessGate> createState() => _SmsAccessGateState();
}

class _SmsAccessGateState extends State<SmsAccessGate> {
  bool _requesting = false;

  @override
  void initState() {
    super.initState();
    // Ask on entry, as CashTrack does. The explanatory screen remains visible
    // underneath the system dialog and provides a clear retry path if denied.
    WidgetsBinding.instance.addPostFrameCallback((_) => _requestAccess());
  }

  Future<void> _requestAccess() async {
    if (_requesting) return;
    setState(() => _requesting = true);
    final status = await Permission.sms.request();
    if (!mounted) return;
    setState(() => _requesting = false);
    if (status.isGranted) {
      Navigator.of(context).pushReplacement(
        MaterialPageRoute(builder: (_) => const DashboardPage(importSmsOnStart: true)),
      );
    }
  }

  void _continueWithoutSms() {
    Navigator.of(context).pushReplacement(
      MaterialPageRoute(builder: (_) => const DashboardPage()),
    );
  }

  @override
  Widget build(BuildContext context) => Scaffold(
        body: SafeArea(
          child: Padding(
            padding: const EdgeInsets.fromLTRB(24, 28, 24, 24),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Container(
                  width: 54,
                  height: 54,
                  decoration: const BoxDecoration(
                    color: Color(0xff5b5ce2),
                    borderRadius: BorderRadius.all(Radius.circular(18)),
                  ),
                  child: const Icon(Icons.account_balance_wallet_rounded, color: Colors.white),
                ),
                const Spacer(),
                Container(
                  width: double.infinity,
                  padding: const EdgeInsets.all(28),
                  decoration: const BoxDecoration(
                    gradient: LinearGradient(
                      colors: [Color(0xff5b5ce2), Color(0xff8378f7)],
                      begin: Alignment.topLeft,
                      end: Alignment.bottomRight,
                    ),
                    borderRadius: BorderRadius.all(Radius.circular(32)),
                  ),
                  child: const Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Icon(Icons.sms_rounded, color: Colors.white, size: 42),
                      SizedBox(height: 24),
                      Text('Meet your private\nspending tracker.',
                          style: TextStyle(color: Colors.white, fontSize: 30, height: 1.08, fontWeight: FontWeight.w800)),
                      SizedBox(height: 12),
                      Text('Allow SMS access to find bank and UPI transaction messages automatically. Personal conversations are ignored, and raw SMS stays encrypted on this device.',
                          style: TextStyle(color: Color(0xffeeedff), fontSize: 15, height: 1.42)),
                    ],
                  ),
                ),
                const SizedBox(height: 24),
                SizedBox(
                  width: double.infinity,
                  height: 54,
                  child: FilledButton.icon(
                    onPressed: _requesting ? null : _requestAccess,
                    icon: _requesting
                        ? const SizedBox(width: 18, height: 18, child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white))
                        : const Icon(Icons.lock_open_rounded),
                    label: Text(_requesting ? 'Requesting access…' : 'Allow SMS access'),
                  ),
                ),
                TextButton(
                  onPressed: _requesting ? null : _continueWithoutSms,
                  child: const Center(child: Text('Continue without SMS for now')),
                ),
              ],
            ),
          ),
        ),
      );
}

class TrainingDiagnostics {
  final int nTrain;
  final int nVal;
  final double lossBefore;
  final double lossAfter;
  final double deltaNormBefore;
  final double deltaNormAfter;
  final double noiseMultiplier;
  final int roundId;
  final int modelVersion;
  final DateTime timestamp;
  final String result;
  TrainingDiagnostics(
      {required this.nTrain,
      required this.nVal,
      required this.lossBefore,
      required this.lossAfter,
      required this.deltaNormBefore,
      required this.deltaNormAfter,
      required this.noiseMultiplier,
      required this.roundId,
      required this.modelVersion,
      required this.timestamp,
      required this.result});
}

class DashboardPage extends StatefulWidget {
  const DashboardPage({super.key, this.importSmsOnStart = false});
  final bool importSmsOnStart;
  @override
  State<DashboardPage> createState() => _DashboardPageState();
}

class _DashboardPageState extends State<DashboardPage> {
  final _smsService = SmsService();
  final _api = BsiApi();
  final _manualController = TextEditingController();
  String _server = 'Connecting to backend...';
  String _message = '';
  int _tab = 0;
  LocalInsights _insights = const LocalInsights(spend: 0, income: 0, categories: {}, transactions: []);
  DeviceInsights? _bsiInsights;
  Map<String, dynamic>? _bootstrap;
  TrainingDiagnostics? _diag;
  bool _busy = false;
  EdgeDevice _edgeForTraining = EdgeDevice(deviceId: 'phone-${Random().nextInt(90000) + 10000}', region: 'Bengaluru');

  @override
  void initState() {
    super.initState();
    _initDevice();
    _refreshStatus();
    _fetchBootstrap();
    _loadFromBox();
    PowerSchedulerService().init(
      onTriggerTraining: () async {
        if (!_busy && _edgeForTraining.transactions.isNotEmpty) {
          await _runTraining();
        }
      },
      onStateChanged: () {
        if (mounted) setState(() {});
      },
    );
    if (widget.importSmsOnStart) {
      WidgetsBinding.instance.addPostFrameCallback((_) => _readSms());
    }
  }

  @override
  void dispose() {
    PowerSchedulerService().dispose();
    super.dispose();
  }

  void _initDevice() {
    try {
      if (Hive.isBoxOpen('settingsBox')) {
        final box = Hive.box('settingsBox');
        String? id = box.get('bsi_device_id');
        if (id == null || id.isEmpty) {
          id = 'phone-${Random().nextInt(90000) + 10000}';
          box.put('bsi_device_id', id);
        }
        _edgeForTraining = EdgeDevice(deviceId: id, region: 'Bengaluru');
      }
    } catch (_) {}
  }

  Future<void> _refreshStatus() async {
    final v = await _api.status();
    if (mounted) setState(() => _server = v);
  }

  Future<void> _fetchBootstrap() async {
    final b = await _api.bootstrap();
    if (mounted) setState(() => _bootstrap = b);
  }

  // ---- Hive smsBox helpers (CashTrack replication) ----
  Box<SmsModel> get _smsBox => Hive.box<SmsModel>(HiveEncryptionService.smsBoxName);

  Transaction _smsModelToTransaction(SmsModel s) {
    final isCredit = s.type == 'credit';
    // tag doubles as category; fallback to Misc
    final cat = (s.tag != null && BsiConfig.categoryIndex.containsKey(s.tag)) ? s.tag! : (isCredit ? 'Income' : 'Misc');
    return Transaction(
      timestamp: s.receivedAt,
      amount: s.amount ?? 0,
      vendor: s.sender,
      channel: (s.paymentMode ?? 'UPI').toUpperCase(),
      category: cat,
      isCredit: isCredit,
      sender: s.sender,
      rawSms: s.body,
    );
  }

  SmsModel _transactionToSmsModel(Transaction t) => SmsModel(
        sender: t.vendor,
        body: t.rawSms ?? '${t.isCredit ? 'credited' : 'debited'} Rs ${t.amount.toStringAsFixed(2)} to ${t.vendor} via ${t.channel}',
        receivedAt: t.timestamp,
        amount: t.amount,
        type: t.isCredit ? 'credit' : 'debit',
        tag: t.category,
        bank: 'UNKNOWN',
        paymentMode: t.channel,
        includeInAnalysis: true,
      );

  Future<void> _persistTransactions(List<Transaction> txns) async {
    for (final t in txns) {
      final m = _transactionToSmsModel(t);
      await SmsDedupService.upsertWithDedup(_smsBox, m);
    }
    // also remove any duplicates that may have existed
    await SmsDedupService.removeExistingDuplicates(_smsBox);
  }

  Future<void> _loadFromBox() async {
    final box = _smsBox;
    final txns = box.values.map(_smsModelToTransaction).toList();
    // sort by time
    txns.sort((a, b) => a.timestamp.compareTo(b.timestamp));
    _rebuildInsights(txns, message: box.isEmpty ? '' : 'Loaded ${txns.length} transactions from encrypted local store (smsBox).');
  }

  void _rebuildInsights(List<Transaction> transactions, {String message = ''}) {
    final categories = <String, double>{};
    var spend = 0.0, income = 0.0;
    for (final tr in transactions) {
      if (tr.isCredit) {
        income += tr.amount;
      } else {
        spend += tr.amount;
        categories[tr.category] = (categories[tr.category] ?? 0) + tr.amount;
      }
    }
    final fresh = EdgeDevice(deviceId: _edgeForTraining.deviceId, region: _edgeForTraining.region);
    fresh.ingestJson(transactions.map((tr) => {
          'ts': tr.timestamp,
          'amount': tr.amount,
          'vendor': tr.vendor,
          'channel': tr.channel,
          'category': tr.category,
          'is_credit': tr.isCredit,
          'is_split': false,
          'split_with': null,
        }).toList());
    final bsi = fresh.localInsights();
    setState(() {
      _insights = LocalInsights(spend: spend, income: income, categories: categories, transactions: transactions);
      _bsiInsights = bsi;
      _edgeForTraining = fresh;
      if (message.isNotEmpty) _message = message;
    });
  }

  Future<void> _readSms() async {
    try {
      final transactions = await _smsService.readTransactions();
      if (transactions.isEmpty) {
        setState(() => _message = 'No bank SMS found on device.');
        return;
      }
      await _persistTransactions(transactions);
      await _loadFromBox();
      setState(() => _message = '${transactions.length} SMS parsed and saved to encrypted smsBox locally. Raw SMS never leaves device.');
      setState(() => _tab = 0);
    } catch (e) {
      setState(() => _message = e.toString().replaceFirst('Exception: ', ''));
    }
  }

  Future<void> _parseManual() async {
    final t = SmsParser.parse(body: _manualController.text);
    if (t == null) {
      setState(() => _message = 'That message does not look like a completed bank transaction.');
      return;
    }
    await _persistTransactions([t]);
    await _loadFromBox();
    setState(() => _message = 'Transaction parsed and saved to encrypted smsBox locally.');
    _manualController.clear();
    setState(() => _tab = 0);
  }

  double _crossEntropy(List<List<double>> probs, List<int> y) {
    double loss = 0;
    for (int i = 0; i < probs.length; i++) {
      final p = probs[i][y[i]].clamp(1e-12, 1.0);
      loss -= log(p);
    }
    return probs.isEmpty ? 0 : loss / probs.length;
  }

  Future<void> _runTraining() async {
    if (_edgeForTraining.transactions.isEmpty) {
      setState(() => _message = 'No transactions in encrypted store to train on.');
      return;
    }
    setState(() => _busy = true);
    await PowerSchedulerService().executeMonitoredTraining(() async {
      try {
        final b = await _api.bootstrap() ?? _bootstrap;
        if (b == null || b['global_flat'] == null) throw Exception('No global model from server');
        final globalFlat = (b['global_flat'] as List).map((e) => (e as num).toDouble()).toList();
        final roundId = (b['round_id'] as num?)?.toInt() ?? 0;
        final modelVersion = (b['model_version'] as num?)?.toInt() ?? 0;
        if (globalFlat.length != BsiConfig.featureDim * BsiConfig.nClasses + BsiConfig.nClasses) {
          throw Exception('global_flat len ${globalFlat.length} != 1584');
        }
        final (xAll, yAll) = _edgeForTraining.trainingTensors();
        final n = xAll.length;
        final nTrain = (n * 0.8).floor();
        final xTrain = xAll.sublist(0, nTrain);
        final yTrain = yAll.sublist(0, nTrain);
        final xVal = nTrain < n ? xAll.sublist(nTrain) : <List<double>>[];
        final yVal = nTrain < n ? yAll.sublist(nTrain) : <int>[];
        final modelBefore = SoftmaxClassifier()..setFlat(List<double>.from(globalFlat));
        final probsBefore = xTrain.isEmpty ? <List<double>>[] : modelBefore.predictProba(xTrain);
        final lossBefore = probsBefore.isEmpty ? 0.0 : _crossEntropy(probsBefore, yTrain);
        final client = FLClient(deviceId: _edgeForTraining.deviceId, X: xTrain, y: yTrain, xVal: xVal, yVal: yVal);
        final modelTmp = SoftmaxClassifier()..setFlat(List<double>.from(globalFlat));
        modelTmp.train(xTrain, yTrain, epochs: BsiConfig.localEpochs, lr: BsiConfig.localLr, batch: BsiConfig.localBatch, seed: 42);
        final rawDelta = List<double>.generate(globalFlat.length, (i) => modelTmp.getFlat()[i] - globalFlat[i]);
        final deltaNormBefore = sqrt(rawDelta.fold(0.0, (a, b) => a + b * b));
        final clipped = clipDelta(rawDelta, BsiConfig.dpClipNorm);
        final deltaNormAfter = sqrt(clipped.fold(0.0, (a, b) => a + b * b));
        final (delta, nEx) = client.localUpdate(List<double>.from(globalFlat), roundSeed: 42, nParticipants: 20);
        final eval = client.evaluate(List<double>.from(globalFlat));
        final cm = eval.$3;
        final ok = await _api.uploadUpdate(
            deviceId: _edgeForTraining.deviceId,
            region: _edgeForTraining.region,
            roundId: roundId,
            modelVersion: modelVersion,
            nExamples: nEx,
            deltaFlat: delta,
            evalExamples: eval.$2,
            confusionMatrix: cm);
        final lossAfter = (() {
          final m = SoftmaxClassifier()..setFlat(List<double>.from(globalFlat));
          final updated = List<double>.generate(globalFlat.length, (i) => globalFlat[i] + delta[i] / max(1, nEx));
          m.setFlat(updated);
          final p = xTrain.isEmpty ? <List<double>>[] : m.predictProba(xTrain);
          return p.isEmpty ? 0.0 : _crossEntropy(p, yTrain);
        })();
        setState(() {
          _diag = TrainingDiagnostics(
              nTrain: nEx, nVal: eval.$2, lossBefore: lossBefore, lossAfter: lossAfter, deltaNormBefore: deltaNormBefore, deltaNormAfter: deltaNormAfter, noiseMultiplier: BsiConfig.dpNoiseMultiplier, roundId: roundId, modelVersion: modelVersion, timestamp: DateTime.now(), result: ok ? 'uploaded' : 'upload failed');
          _message = ok ? 'Delta uploaded (len ${delta.length}, norm ${deltaNormAfter.toStringAsFixed(3)}). Encrypted rows stayed on device.' : 'Upload failed';
          _bootstrap = b;
        });
        if (ok) {
          await _uploadSummary();
        }
        await _refreshStatus();
      } catch (e) {
        setState(() => _message = e.toString().replaceFirst('Exception: ', ''));
      } finally {
        if (mounted) setState(() => _busy = false);
      }
    }, () {
      if (mounted) setState(() {});
    });
  }

  Future<void> _uploadSummary() async {
    try {
      final s = _edgeForTraining.cloudSummary();
      final ok = await _api.uploadSummary(s);
      setState(() => _message = ok ? 'Privacy-safe summary from encrypted store uploaded. Raw SMS stayed on device.' : 'Summary upload failed');
      await _refreshStatus();
    } catch (e) {
      setState(() => _message = e.toString().replaceFirst('Exception: ', ''));
    }
  }

  Future<void> _advanceRound() async {
    final r = await _api.advanceRound(minUpdates: 1);
    if (r != null) {
      setState(() => _message = 'Round advanced → round ${r['round_id']} model ${r['model_version']}');
      await _fetchBootstrap();
      await _refreshStatus();
    } else {
      setState(() => _message = 'Round advance failed (check connection or pending updates)');
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
        backgroundColor: const Color(0xfff7f7fb),
        body: SafeArea(child: IndexedStack(index: _tab, children: [_home(), _transactions(), _insightsTab(), _training()])),
        bottomNavigationBar: NavigationBar(
            selectedIndex: _tab,
            onDestinationSelected: (v) => setState(() => _tab = v),
            destinations: const [
              NavigationDestination(icon: Icon(Icons.insights_outlined), label: 'Overview'),
              NavigationDestination(icon: Icon(Icons.receipt_long_outlined), label: 'Transactions'),
              NavigationDestination(icon: Icon(Icons.analytics_outlined), label: 'Insights'),
              NavigationDestination(icon: Icon(Icons.model_training_outlined), label: 'Training'),
            ]),
      );

  Widget _shell({required String title, required Widget child}) => SingleChildScrollView(
      padding: const EdgeInsets.fromLTRB(24, 26, 24, 30),
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        const Text('BSI WALLET  /  PRIVATE BY DESIGN', style: TextStyle(color: Color(0xff5b5ce2), fontWeight: FontWeight.w800, letterSpacing: 1.2, fontSize: 11)),
        const SizedBox(height: 6),
        Text(title, style: const TextStyle(color: Color(0xff1e1d2b), fontSize: 32, height: 1.08, fontWeight: FontWeight.w800)),
        const SizedBox(height: 5),
        Text(_server, style: const TextStyle(color: Color(0xff5e5c70), fontWeight: FontWeight.w600)),
        const SizedBox(height: 22),
        child,
        if (_message.isNotEmpty) Padding(padding: const EdgeInsets.only(top: 18), child: Text(_message, style: const TextStyle(color: Color(0xff34735d), fontWeight: FontWeight.w700))),
      ]));

  Widget _home() => _shell(
      title: 'Spend, kept private.',
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Container(width: double.infinity, decoration: const BoxDecoration(gradient: LinearGradient(colors: [Color(0xff202039), Color(0xff393962)]), borderRadius: BorderRadius.all(Radius.circular(28))), padding: const EdgeInsets.all(22), child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          const Text('LOCAL OVERVIEW', style: TextStyle(color: Color(0xffbcbaff), fontWeight: FontWeight.w800, letterSpacing: 1.5)),
          Text('₹${_insights.spend.toStringAsFixed(0)}', style: const TextStyle(color: Colors.white, fontSize: 38, fontWeight: FontWeight.w800)),
          Text('${_insights.transactions.length} transactions in encrypted smsBox', style: const TextStyle(color: Color(0xffb5c0bd))),
          if (_bootstrap != null) Text('bootstrap round ${_bootstrap!['round_id']} · v${_bootstrap!['model_version']} · dim ${_bootstrap!['config']?['feature_dim'] ?? 143}', style: const TextStyle(color: Color(0xffb5c0bd), fontSize: 12)),
          Text('Box: ${_smsBox.length} rows · HiveAesCipher (SQLCipher stand-in)', style: const TextStyle(color: Color(0xffb5c0bd), fontSize: 11)),
        ])),
        const SizedBox(height: 22),
        Row(children: [_metric('Income', _insights.income), _metric('Categories', _insights.categories.length.toDouble())]),
        const SizedBox(height: 22),
        const Text('Category totals (from encrypted store)', style: TextStyle(color: Color(0xff162329), fontSize: 21, fontWeight: FontWeight.w800)),
        ..._insights.categories.entries.map((e) => ListTile(contentPadding: EdgeInsets.zero, title: Text(e.key), trailing: Text('₹${e.value.toStringAsFixed(0)}', style: const TextStyle(fontWeight: FontWeight.w800)))),
      ]));

  Widget _metric(String label, double value) => Expanded(child: Container(margin: const EdgeInsets.only(right: 8), padding: const EdgeInsets.all(16), decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(20)), child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [Text(value.toStringAsFixed(0), style: const TextStyle(fontSize: 21, fontWeight: FontWeight.w800)), Text(label, style: const TextStyle(color: Color(0xff657178)))])));

  Widget _transactions() => _shell(
      title: 'Your transactions.',
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        FilledButton.icon(onPressed: _readSms, icon: const Icon(Icons.sms_outlined), label: const Text('Read bank SMS inbox → encrypted store')),
        const SizedBox(height: 8),
        const Text('1) SMS permission → 2) parse locally → 3) encrypt with HiveAesCipher (key in Android Keystore) → 4) dedup & save to smsBox. Raw text never leaves device.', style: TextStyle(color: Color(0xff657178))),
        const SizedBox(height: 22),
        TextField(controller: _manualController, maxLines: 4, decoration: const InputDecoration(labelText: 'Paste one bank SMS', filled: true, fillColor: Colors.white, border: OutlineInputBorder())),
        const SizedBox(height: 8),
        OutlinedButton.icon(onPressed: _parseManual, icon: const Icon(Icons.add), label: const Text('Parse & store locally')),
        const SizedBox(height: 20),
        ..._insights.transactions.reversed.take(20).map((tr) => ListTile(contentPadding: EdgeInsets.zero, title: Text(tr.vendor), subtitle: Text('${tr.category} · ${tr.channel}'), trailing: Text('${tr.isCredit ? '+' : '-'} ₹${tr.amount.toStringAsFixed(2)}', style: const TextStyle(fontWeight: FontWeight.w800)))),
      ]));

  Widget _insightsTab() {
    final ins = _bsiInsights;
    if (ins == null) return _shell(title: 'On-device insights.', child: const Text('Add transactions to see anomalies, recurring bills and forecast — all computed on this device from encrypted store, no network.', style: TextStyle(color: Color(0xff657178))));
    return _shell(
        title: 'On-device insights.',
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          const Text('Anomaly · Recurring · Forecast — computed locally from encrypted smsBox.', style: TextStyle(color: Color(0xff657178))),
          const SizedBox(height: 18),
          _card('Anomalies (robust Z ≥ ${BsiConfig.anomalyZThreshold})', ins.anomalies.isEmpty ? const Text('No anomalies', style: TextStyle(color: Color(0xff657178))) : Column(children: ins.anomalies.map((a) => ListTile(dense: true, contentPadding: EdgeInsets.zero, title: Text('${a.category} · ₹${a.amount.toStringAsFixed(0)}'), subtitle: Text(a.reason))).toList())),
          const SizedBox(height: 12),
          _card('Recurring / Frequent', ins.recurring.isEmpty ? const Text('No recurring pattern (need ≥3 per vendor)', style: TextStyle(color: Color(0xff657178))) : Column(children: ins.recurring.map((r) => ListTile(dense: true, contentPadding: EdgeInsets.zero, title: Text('${r.vendor} · ${r.category}'), subtitle: Text('${r.kind} · every ${r.periodDays.toStringAsFixed(1)}d · ${r.count}×'), trailing: Text('₹${r.monthlyEstimate.toStringAsFixed(0)}/mo', style: const TextStyle(fontWeight: FontWeight.w800)))).toList())),
          const SizedBox(height: 12),
          _card('30-day forecast', Column(crossAxisAlignment: CrossAxisAlignment.start, children: [Text('₹${ins.forecastTotal.toStringAsFixed(0)} predicted total', style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 20)), Text('MAPE ${ins.forecastMape.toStringAsFixed(3)} · ${ins.forecastMape <= BsiConfig.gateMaxForecastMape ? '≤ gate' : '> gate'}', style: const TextStyle(color: Color(0xff657178)))])),
        ]));
  }

  Widget _card(String title, Widget child) => Container(width: double.infinity, padding: const EdgeInsets.all(18), decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(22)), child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [Text(title, style: const TextStyle(fontWeight: FontWeight.w800)), const SizedBox(height: 8), child]));

  Widget _training() => _shell(
      title: 'Training, kept local.',
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        const Text('Only clipped, DP-noised deltas and aggregate summaries from encrypted store go to network. Raw SMS/rows never leave.', style: TextStyle(color: Color(0xff657178))),
        const SizedBox(height: 20),
        Wrap(spacing: 10, runSpacing: 10, children: [
          FilledButton.icon(onPressed: _busy || _edgeForTraining.transactions.isEmpty ? null : _runTraining, icon: _busy ? const SizedBox(width: 16, height: 16, child: CircularProgressIndicator(strokeWidth: 2)) : const Icon(Icons.model_training), label: Text(_busy ? 'Training...' : 'Train & upload delta')),
          OutlinedButton.icon(onPressed: _edgeForTraining.transactions.isEmpty ? null : _uploadSummary, icon: const Icon(Icons.cloud_upload_outlined), label: const Text('Upload summary')),
          OutlinedButton.icon(onPressed: _advanceRound, icon: const Icon(Icons.skip_next), label: const Text('Advance round')),
          TextButton.icon(onPressed: _fetchBootstrap, icon: const Icon(Icons.refresh), label: const Text('Refresh bootstrap')),
          ElevatedButton.icon(
            style: ElevatedButton.styleFrom(
              backgroundColor: const Color(0xff5b5ce2),
              foregroundColor: Colors.white,
            ),
            onPressed: () => Navigator.of(context).push(
              MaterialPageRoute(
                builder: (_) => DiagnosticsScreen(
                  roundId: (_bootstrap?['round_id'] as num?)?.toInt() ?? 1,
                  modelVersion: (_bootstrap?['model_version'] as num?)?.toInt() ?? 1,
                  localExamples: _edgeForTraining.transactions.length,
                  lossBefore: _diag?.lossBefore ?? 0.0,
                  lossAfter: _diag?.lossAfter ?? 0.0,
                  rawDeltaNorm: _diag?.deltaNormBefore ?? 0.0,
                  clippedDeltaNorm: _diag?.deltaNormAfter ?? 0.0,
                  isUploading: _busy,
                  onRunTraining: _runTraining,
                  onUploadSummary: _uploadSummary,
                  onAdvanceRound: _advanceRound,
                ),
              ),
            ),
            icon: const Icon(Icons.analytics_outlined),
            label: const Text('BSI Edge AI Diagnostics'),
          ),
        ]),
        const SizedBox(height: 18),
        _powerCard(),
        if (_diag != null) ...[
          const SizedBox(height: 14),
          _diagnosticsCard(_diag!),
        ],
        if (_bootstrap != null) ...[
          const SizedBox(height: 12),
          Container(width: double.infinity, color: Colors.white, padding: const EdgeInsets.all(14), child: Text('bootstrap: round ${_bootstrap!['round_id']} · model ${_bootstrap!['model_version']} · pending ${_bootstrap?['pending_updates'] ?? '?'} · feature_dim ${_bootstrap!['config']?['feature_dim'] ?? 143}', style: const TextStyle(fontSize: 12, color: Color(0xff657178)))),
        ],
        const SizedBox(height: 12),
        Container(width: double.infinity, color: Colors.white, padding: const EdgeInsets.all(12), child: Text('smsBox: ${_smsBox.length} encrypted rows · HiveAesCipher key in SecureStorage · dedup by type|amount|sec', style: const TextStyle(fontSize: 11, color: Color(0xff657178)))),
        const SizedBox(height: 8),
        const Text('Acceptance: feature_dim 143 · n_classes 11 · params 1584 · delta clipped 2.0 + local Gaussian (distributed) before upload.', style: TextStyle(fontSize: 12, color: Color(0xff657178))),
      ]));

  Widget _diagnosticsCard(TrainingDiagnostics d) => Container(width: double.infinity, color: Colors.white, padding: const EdgeInsets.all(16), child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        const Text('Training diagnostics (proves on-device training)', style: TextStyle(fontWeight: FontWeight.w800)),
        const SizedBox(height: 10),
        _row('local train examples', '${d.nTrain}'),
        _row('local val examples', '${d.nVal}'),
        _row('loss before', d.lossBefore.toStringAsFixed(4)),
        _row('loss after', d.lossAfter.toStringAsFixed(4)),
        _row('delta norm before clip', d.deltaNormBefore.toStringAsFixed(4)),
        _row('delta norm after clip', d.deltaNormAfter.toStringAsFixed(4)),
        _row('local noise multiplier', d.noiseMultiplier.toStringAsFixed(2)),
        _row('round id', '${d.roundId}'),
        _row('model version', '${d.modelVersion}'),
        _row('timestamp', d.timestamp.toIso8601String()),
        _row('result', d.result),
      ]));

  Widget _powerCard() {
    final ps = PowerSchedulerService();
    final isChg = ps.isCharging;
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(16),
        border: Border.all(
          color: isChg ? const Color(0xff10b981) : const Color(0xffe2e8f0),
          width: isChg ? 1.5 : 1,
        ),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Row(
                children: [
                  Icon(
                    isChg ? Icons.battery_charging_full : Icons.battery_std,
                    color: isChg ? const Color(0xff10b981) : const Color(0xff657178),
                    size: 22,
                  ),
                  const SizedBox(width: 8),
                  const Text(
                    'Power & Battery Profile',
                    style: TextStyle(fontWeight: FontWeight.w800, fontSize: 14),
                  ),
                ],
              ),
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                decoration: BoxDecoration(
                  color: isChg ? const Color(0xffecfdf5) : const Color(0xfff1f5f9),
                  borderRadius: BorderRadius.circular(8),
                ),
                child: Text(
                  isChg ? 'AC WALL POWER' : 'BATTERY (${ps.batteryLevel}%)',
                  style: TextStyle(
                    color: isChg ? const Color(0xff059669) : const Color(0xff475569),
                    fontWeight: FontWeight.w800,
                    fontSize: 10,
                  ),
                ),
              ),
            ],
          ),
          const SizedBox(height: 12),
          Row(
            children: [
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text('Measured Drain',
                        style: TextStyle(fontSize: 11, color: Color(0xff657178))),
                    const SizedBox(height: 2),
                    Text(
                      '${ps.lastMeasuredDrain.toStringAsFixed(2)}%',
                      style: TextStyle(
                        fontSize: 18,
                        fontWeight: FontWeight.w900,
                        color: ps.lastMeasuredDrain == 0.0
                            ? const Color(0xff10b981)
                            : const Color(0xfff59e0b),
                      ),
                    ),
                  ],
                ),
              ),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text('Hardware Policy',
                        style: TextStyle(fontSize: 11, color: Color(0xff657178))),
                    const SizedBox(height: 2),
                    Text(
                      isChg ? 'Zero Cell Depletion' : 'Micro-Burst (<0.001%)',
                      style: const TextStyle(
                          fontSize: 12,
                          fontWeight: FontWeight.w700,
                          color: Color(0xff1e293b)),
                    ),
                  ],
                ),
              ),
            ],
          ),
          const Divider(height: 20),
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Text('Auto-Train on Charging',
                      style: TextStyle(fontWeight: FontWeight.w700, fontSize: 13)),
                  Text(
                    'Triggers every ${ps.intervalMinutes}m on AC power',
                    style: const TextStyle(fontSize: 11, color: Color(0xff657178)),
                  ),
                ],
              ),
              Switch(
                value: ps.autoTrainingEnabled,
                activeColor: const Color(0xff10b981),
                onChanged: (val) {
                  ps.setAutoTrainingEnabled(val, () {
                    if (mounted) setState(() {});
                  });
                },
              ),
            ],
          ),
          if (ps.lastStatusMessage.isNotEmpty) ...[
            const SizedBox(height: 6),
            Text(
              'Status: ${ps.lastStatusMessage}',
              style: const TextStyle(
                  fontSize: 11,
                  fontStyle: FontStyle.italic,
                  color: Color(0xff64748b)),
            ),
          ],
        ],
      ),
    );
  }

  Widget _row(String k, String v) => Padding(padding: const EdgeInsets.symmetric(vertical: 3), child: Row(mainAxisAlignment: MainAxisAlignment.spaceBetween, children: [Text(k, style: const TextStyle(color: Color(0xff657178), fontSize: 12)), Text(v, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 12))]));
}
