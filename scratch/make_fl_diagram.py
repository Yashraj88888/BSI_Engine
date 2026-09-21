import os
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patches as patches

out_dir = os.path.abspath("artifacts/report_assets")
os.makedirs(out_dir, exist_ok=True)
out_path = os.path.join(out_dir, "fig_fl_aggregation_flow.png")

fig, ax = plt.subplots(figsize=(12, 7.5), dpi=300)
ax.set_xlim(0, 100)
ax.set_ylim(0, 100)
ax.axis('off')

# Global background
fig.patch.set_facecolor('#FFFFFF')

# Title & Subtitle Banner
ax.text(50, 97.5, "FEDERATED EDGE INTELLIGENCE & PARAMETER AGGREGATION ARCHITECTURE", 
        ha="center", va="center", fontsize=13, fontweight="bold", color="#1E3A8A")
ax.text(50, 95.0, "Collaborative Learning Without Centralization: Raw Financial Data Remains 100% on Edge Devices", 
        ha="center", va="center", fontsize=9.5, color="#475569", style="italic")

# ==============================================================================
# SECTION 1: EDGE FLEET (3 MULTIPLE PHONES) - Left / Bottom Region
# ==============================================================================
# Edge Container Box
rect_edge = patches.FancyBboxPatch((2, 6), 56, 85, boxstyle="round,pad=1.2",
                                   fc="#F8FAFC", ec="#3B82F6", lw=2, linestyle="-")
ax.add_patch(rect_edge)
ax.text(30, 88.5, "DISTRIBUTED EDGE FLEET (100+ Android / iOS Phones)", 
        ha="center", va="center", fontsize=10.5, fontweight="bold", color="#1E40AF")
ax.text(30, 86.5, "Private On-Device Ingestion, Local Softmax SGD & Privacy Shield", 
        ha="center", va="center", fontsize=8, color="#64748B")

phones_data = [
    (11, "Phone 1 (Bengaluru)", "#EFF6FF", "#3B82F6", [
        ("Raw SMS Alerts", "₹450 Swiggy, ₹1.2k Uber", "#DBEAFE", "#1D4ED8"),
        ("SQLCipher AES-256", "Hardware Key Encrypted", "#FEF3C7", "#D97706"),
        ("Local Softmax Model", "12 Epochs SGD (Pure Dart)", "#E0E7FF", "#4338CA"),
        ("Privacy Defense", "L2 Clip (C=2.0) + DP Noise (σ=1.2)", "#FEE2E2", "#DC2626"),
    ]),
    (30, "Phone 2 (Mumbai)", "#F0FDF4", "#10B981", [
        ("Raw SMS Alerts", "₹22k Rent, ₹850 Reliance", "#DCFCE7", "#15803D"),
        ("SQLCipher AES-256", "Hardware Key Encrypted", "#FEF3C7", "#D97706"),
        ("Local Softmax Model", "12 Epochs SGD (Pure Dart)", "#E0E7FF", "#4338CA"),
        ("Privacy Defense", "L2 Clip (C=2.0) + DP Noise (σ=1.2)", "#FEE2E2", "#DC2626"),
    ]),
    (49, "Phone N (Delhi-NCR)", "#FAF5FF", "#8B5CF6", [
        ("Raw SMS Alerts", "₹65k Salary, ₹3.1k Groceries", "#F3E8FF", "#7E22CE"),
        ("SQLCipher AES-256", "Hardware Key Encrypted", "#FEF3C7", "#D97706"),
        ("Local Softmax Model", "12 Epochs SGD (Pure Dart)", "#E0E7FF", "#4338CA"),
        ("Privacy Defense", "L2 Clip (C=2.0) + DP Noise (σ=1.2)", "#FEE2E2", "#DC2626"),
    ]),
]

for center_x, p_title, bg_col, border_col, sub_boxes in phones_data:
    # Phone frame
    phone_box = patches.FancyBboxPatch((center_x - 8, 10), 16, 73, boxstyle="round,pad=0.8",
                                       fc=bg_col, ec=border_col, lw=1.5)
    ax.add_patch(phone_box)
    # Phone header
    ax.text(center_x, 81, p_title, ha="center", va="center", fontsize=8.5, fontweight="bold", color="#1E293B")
    
    # Sub components
    y_positions = [69, 53, 37, 21]
    for idx, (title, desc, s_bg, s_bd) in enumerate(sub_boxes):
        y_pos = y_positions[idx]
        sb = patches.FancyBboxPatch((center_x - 7.2, y_pos - 5.5), 14.4, 11, boxstyle="round,pad=0.4",
                                    fc=s_bg, ec=s_bd, lw=1)
        ax.add_patch(sb)
        ax.text(center_x, y_pos + 1.8, title, ha="center", va="center", fontsize=7.2, fontweight="bold", color="#1E293B")
        ax.text(center_x, y_pos - 2.2, desc, ha="center", va="center", fontsize=6.2, color="#334155")
        
        # Connectors within phone
        if idx < 3:
            ax.annotate("", xy=(center_x, y_pos - 5.5), xytext=(center_x, y_positions[idx+1] + 5.5),
                        arrowprops=dict(arrowstyle="<-", color="#94A3B8", lw=1))

# ==============================================================================
# SECTION 2: THE PRIVACY FIREWALL & TRANSMISSION PERIMETER
# ==============================================================================
ax.plot([59.5, 59.5], [6, 91], color="#DC2626", lw=2, linestyle=":")
ax.text(59.5, 48.5, "CRYPTOGRAPHIC PRIVACY BOUNDARY\nZero Raw Financial Data Leaves Edge", 
        ha="center", va="center", fontsize=8, fontweight="bold", color="#B91C1C",
        rotation=90, bbox=dict(boxstyle="square,pad=0.5", fc="#FEF2F2", ec="#EF4444", lw=1))

# Transmitted parameters arrow
for cx, cy in [(11, 10), (30, 10), (49, 10)]:
    ax.annotate("", xy=(63, 20), xytext=(cx, cy),
                arrowprops=dict(arrowstyle="->", color="#2563EB", lw=1.8, linestyle="--",
                                connectionstyle="arc3,rad=-0.2"))

# Uplink banner
uplink_text = "UPLINK: Noisy Parameter Deltas Only (1,584 Floats)\nΔθ_noisy = Clip(Δθ, C=2.0) + Gaussian(σ=1.2) + SecAgg Mask"
ax.text(48, 5, uplink_text, ha="center", va="center", fontsize=8, fontweight="bold", color="#1E40AF",
        bbox=dict(boxstyle="round,pad=0.4", fc="#DBEAFE", ec="#2563EB", lw=1.2))

# ==============================================================================
# SECTION 3: CLOUD COORDINATOR & SECURE AGGREGATION - Right Region
# ==============================================================================
rect_cloud = patches.FancyBboxPatch((63, 6), 35, 85, boxstyle="round,pad=1.2",
                                    fc="#F8FAFC", ec="#10B981", lw=2, linestyle="-")
ax.add_patch(rect_cloud)
ax.text(80.5, 88.5, "CENTRAL CLOUD COORDINATOR (Python / Flask)", 
        ha="center", va="center", fontsize=10.5, fontweight="bold", color="#065F46")
ax.text(80.5, 86.5, "SecAgg+ Aggregator, Global Optimization & Governance", 
        ha="center", va="center", fontsize=8, color="#64748B")

cloud_boxes = [
    (80.5, 76, "1. SecAgg+ Secure Aggregator", "Pairwise zero-sum masks cancel out exactly:\n∑ (Δθ_u + r_u) = ∑ Δθ_u  (Zero leakage)", "#D1FAE5", "#059669"),
    (80.5, 59, "2. FedOpt Global Optimization", "W_(t+1) = W_t + η_s · Δ_mean\nServer lr η_s = 2.2 with 0.95 round decay", "#ECFDF5", "#047857"),
    (80.5, 42, "3. Knowledge Distillation Engine", "Global Teacher → Mobile Student (0.008 ms)\n83.7% Agreement with 58,000x latency compression", "#E0F2FE", "#0284C7"),
    (80.5, 25, "4. MLOps Governance Gates", "Accuracy: 91.72% (PASS) | MAPE: 13.24% (PASS)\nAUC: 0.990 (PASS) | Privacy: ε=6.007 (PASS)", "#FEF3C7", "#D97706"),
]

for cx, cy, title, desc, bg, bd in cloud_boxes:
    box = patches.FancyBboxPatch((cx - 15.5, cy - 6), 31, 12, boxstyle="round,pad=0.5",
                                 fc=bg, ec=bd, lw=1.2)
    ax.add_patch(box)
    ax.text(cx, cy + 2.2, title, ha="center", va="center", fontsize=8.5, fontweight="bold", color="#1E293B")
    ax.text(cx, cy - 2.5, desc, ha="center", va="center", fontsize=6.8, color="#334155")

# Flow arrows inside cloud
for y1, y2 in [(70, 65), (53, 48), (36, 31)]:
    ax.annotate("", xy=(80.5, y2), xytext=(80.5, y1),
                arrowprops=dict(arrowstyle="->", color="#10B981", lw=1.8))

# ==============================================================================
# SECTION 4: REAL-TIME WEB DASHBOARD - Right Bottom Banner
# ==============================================================================
dash_box = patches.FancyBboxPatch((65, 8.5), 31, 8.5, boxstyle="round,pad=0.5",
                                  fc="#1E3A8A", ec="#172554", lw=1.5)
ax.add_patch(dash_box)
ax.text(80.5, 14, "LIVE EXECUTIVE WEB DASHBOARD (Port 5050)", 
        ha="center", va="center", fontsize=8.5, fontweight="bold", color="#FFFFFF")
ax.text(80.5, 10.5, "7 Real-Time Tabs: Overview, AI, Privacy, Trends, Analytics, Reconciliation, Graph", 
        ha="center", va="center", fontsize=6.5, color="#93C5FD")

ax.annotate("", xy=(80.5, 17), xytext=(80.5, 19),
            arrowprops=dict(arrowstyle="->", color="#1E3A8A", lw=2))

# ==============================================================================
# SECTION 5: DOWNLINK (UPDATED MODEL RETURNED TO PHONES)
# ==============================================================================
ax.annotate("DOWNLINK: Compact Distilled Student Model (1,584 Floats) Dispatched to Phones for Offline Inference", 
            xy=(25, 84.5), xytext=(65, 84.5),
            arrowprops=dict(arrowstyle="->", color="#0284C7", lw=2, linestyle="-.",
                            connectionstyle="arc3,rad=0.15"),
            ha="center", va="bottom", fontsize=7.8, fontweight="bold", color="#0369A1")

plt.tight_layout()
plt.savefig(out_path, dpi=300, facecolor=fig.get_facecolor(), edgecolor='none')
plt.close()
print("SUCCESS: Generated architecture flow diagram at:", out_path)
