import { StatusBar } from 'expo-status-bar';
import { useEffect, useState } from 'react';
import { SafeAreaProvider, SafeAreaView } from 'react-native-safe-area-context';
import { Pressable, ScrollView, StyleSheet, Text, TextInput, View } from 'react-native';
import { advanceRound, getBootstrap, getStatus, uploadLocalResult } from './src/api';
import { TransactionInput } from './src/contract';
import { LocalResult, processLocally } from './src/localEngine';

const SAMPLE_RECORDS = `[
  {"ts":"2026-08-20T09:15:00","amount":240,"vendor":"Fresh Mart","channel":"UPI","category":"Groceries"},
  {"ts":"2026-08-21T18:30:00","sms":"Debited Rs. 480 to Metro Cafe via UPI on 21-Aug-26 18:30","category":"Food"},
  {"ts":"2026-08-22T08:00:00","amount":42000,"vendor":"Acme Payroll","channel":"NETBANKING","category":"Income"}
]`;

export default function App() {
  const [tab, setTab] = useState<'home' | 'transactions' | 'training'>('home');
  const [deviceId, setDeviceId] = useState('phone-a');
  const [region, setRegion] = useState('Bengaluru');
  const [records, setRecords] = useState(SAMPLE_RECORDS);
  const [preview, setPreview] = useState<LocalResult | null>(null);
  const [server, setServer] = useState('Connecting to backend...');
  const [message, setMessage] = useState('');

  useEffect(() => { getStatus().then((s) => setServer(`Round ${s.round_id} · model ${s.model_version} · ${s.pending_updates} pending`)).catch((error) => setServer(error instanceof Error ? error.message : 'Backend unavailable')); }, []);

  async function runPreview() {
    try {
      const bootstrap = await getBootstrap();
      const data = await processLocally(JSON.parse(records) as TransactionInput[], deviceId, region, bootstrap);
      setPreview(data); setTab('home'); setMessage('Processed locally. Raw records were not uploaded.');
    } catch (error) { setMessage(error instanceof Error ? error.message : 'Preview failed'); }
  }

  async function upload() {
    if (!preview) return;
    try { await uploadLocalResult({ summary: preview.summary, update: { ...preview.update, device_id: preview.transactions.length ? deviceId : 'unknown', region } }); setMessage('Privacy-safe summary and model delta uploaded.'); }
    catch (error) { setMessage(error instanceof Error ? error.message : 'Upload failed'); }
  }

  async function advance() {
    try { const result = await advanceRound(); setMessage(`Round ${result.completed_round} advanced to model ${result.next_model_version}.`); }
    catch (error) { setMessage(error instanceof Error ? error.message : 'Round advance failed'); }
  }

  const metrics = preview?.diagnostics;
  return (
    <SafeAreaProvider>
      <SafeAreaView style={styles.container}>
        <StatusBar style="auto" />
        <ScrollView contentContainerStyle={styles.content}>
        <Text style={styles.kicker}>BSI / ON-DEVICE</Text>
        <Text style={styles.title}>Spend, kept private.</Text>
        <Text style={styles.subtitle}>A local-first expense companion for parsing, insight and federated learning.</Text>
        <Text style={styles.server}>{server}</Text>

        <View style={styles.tabs}>{(['home', 'transactions', 'training'] as const).map((item) => <Pressable key={item} onPress={() => setTab(item)} style={[styles.tab, tab === item && styles.activeTab]}><Text style={[styles.tabText, tab === item && styles.activeTabText]}>{item}</Text></Pressable>)}</View>

        {tab === 'home' && <View>
          <View style={styles.hero}><Text style={styles.heroLabel}>LOCAL OVERVIEW</Text><Text style={styles.heroNumber}>{preview ? `₹${Object.values(preview.insights.category_totals).reduce((a, b) => a + b, 0).toLocaleString('en-IN')}` : '₹0'}</Text><Text style={styles.heroCaption}>tracked spend from your device</Text></View>
          <Text style={styles.sectionTitle}>Your signals</Text>
          <View style={styles.grid}><Metric label="Forecast / 30d" value={preview ? `₹${preview.insights.forecast_total.toLocaleString('en-IN')}` : '--'} /><Metric label="Anomalies" value={preview ? String(preview.insights.anomalies.length) : '--'} /><Metric label="Recurring" value={preview ? String(preview.insights.recurring.length) : '--'} /><Metric label="Training rows" value={metrics ? String(metrics.training_examples) : '--'} /></View>
          {preview && <><Text style={styles.sectionTitle}>Category totals</Text>{Object.entries(preview.insights.category_totals).map(([category, amount]) => <View style={styles.row} key={category}><Text style={styles.rowLabel}>{category}</Text><Text style={styles.rowValue}>₹{amount.toLocaleString('en-IN')}</Text></View>)}</>}
        </View>}

        {tab === 'transactions' && <View><Text style={styles.sectionTitle}>Test data input</Text><Text style={styles.help}>Paste the existing JSON format. Records with an sms field are parsed by the local reference pipeline.</Text><TextInput style={styles.input} value={deviceId} onChangeText={setDeviceId} placeholder="Device ID" /><TextInput style={styles.input} value={region} onChangeText={setRegion} placeholder="Region" /><TextInput style={[styles.input, styles.editor]} value={records} onChangeText={setRecords} multiline autoCapitalize="none" /><Pressable style={styles.primary} onPress={runPreview}><Text style={styles.buttonText}>Run local preview</Text></Pressable></View>}

        {tab === 'training' && <View><Text style={styles.sectionTitle}>Training diagnostics</Text><View style={styles.grid}><Metric label="Training examples" value={metrics ? String(metrics.training_examples) : '--'} /><Metric label="Validation examples" value={metrics ? String(metrics.validation_examples) : '--'} /><Metric label="Delta norm" value={metrics ? metrics.delta_norm_after_clipping.toFixed(3) : '--'} /><Metric label="Round / version" value={metrics ? `${metrics.round_id} / ${metrics.model_version}` : '--'} /></View><Text style={styles.privacy}>Only the clipped, noised 1,584-value model delta and aggregate summary are sent to the server. Raw transactions, features and labels stay on this device.</Text><Pressable style={[styles.primary, !preview && styles.disabled]} disabled={!preview} onPress={upload}><Text style={styles.buttonText}>Upload privacy-safe update</Text></Pressable><Pressable style={styles.secondary} onPress={advance}><Text style={styles.secondaryText}>Advance development round</Text></Pressable></View>}
        {!!message && <Text style={styles.message}>{message}</Text>}
        </ScrollView>
      </SafeAreaView>
    </SafeAreaProvider>
  );
}

function Metric({ label, value }: { label: string; value: string }) { return <View style={styles.metric}><Text style={styles.metricValue}>{value}</Text><Text style={styles.metricLabel}>{label}</Text></View>; }

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#f3f0e8',
  },
  content: { padding: 24, paddingBottom: 50 },
  kicker: { color: '#cf573e', fontSize: 12, fontWeight: '800', letterSpacing: 2 },
  title: { color: '#162329', fontSize: 40, fontWeight: '800', lineHeight: 44, marginTop: 10 },
  subtitle: { color: '#657178', fontSize: 16, lineHeight: 23, marginTop: 12, maxWidth: 340 },
  server: { color: '#34735d', fontSize: 12, fontWeight: '700', marginTop: 18 },
  tabs: { flexDirection: 'row', borderBottomWidth: 1, borderBottomColor: '#d8d3c8', marginTop: 26 },
  tab: { paddingVertical: 13, marginRight: 22 }, activeTab: { borderBottomWidth: 3, borderBottomColor: '#cf573e' }, tabText: { color: '#7b8589', fontWeight: '700', textTransform: 'capitalize' }, activeTabText: { color: '#162329' },
  hero: { backgroundColor: '#162329', padding: 22, marginTop: 22 }, heroLabel: { color: '#f0a48f', fontSize: 11, fontWeight: '800', letterSpacing: 1.5 }, heroNumber: { color: '#fff', fontSize: 38, fontWeight: '800', marginTop: 18 }, heroCaption: { color: '#b5c0bd', marginTop: 3 },
  sectionTitle: { color: '#162329', fontSize: 21, fontWeight: '800', marginTop: 26, marginBottom: 12 }, grid: { flexDirection: 'row', flexWrap: 'wrap', gap: 10 }, metric: { width: '47%', backgroundColor: '#fff', borderTopWidth: 3, borderTopColor: '#cf573e', padding: 13 }, metricValue: { color: '#162329', fontSize: 20, fontWeight: '800' }, metricLabel: { color: '#7b8589', fontSize: 11, marginTop: 5 }, row: { flexDirection: 'row', justifyContent: 'space-between', paddingVertical: 13, borderBottomWidth: 1, borderBottomColor: '#ddd8cf' }, rowLabel: { color: '#34434a', fontWeight: '600' }, rowValue: { color: '#162329', fontWeight: '800' }, help: { color: '#657178', lineHeight: 21, marginBottom: 12 }, input: { backgroundColor: '#fff', borderWidth: 1, borderColor: '#d8d3c8', padding: 13, marginBottom: 10, color: '#162329', fontSize: 14 }, editor: { minHeight: 230, textAlignVertical: 'top', fontFamily: 'monospace' }, primary: { backgroundColor: '#cf573e', padding: 15, alignItems: 'center', marginTop: 4 }, disabled: { opacity: .45 }, buttonText: { color: '#fff', fontWeight: '800' }, secondary: { borderWidth: 1, borderColor: '#162329', padding: 14, alignItems: 'center', marginTop: 10 }, secondaryText: { color: '#162329', fontWeight: '800' }, privacy: { color: '#657178', backgroundColor: '#e5e0d5', padding: 15, lineHeight: 20, marginVertical: 18 }, message: { color: '#34735d', fontWeight: '700', marginTop: 20 },
});
