import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

plt.figure(figsize=(4, 3))
plt.plot([1, 2, 3], [4, 5, 6], color='#1E3A8A', lw=2)
plt.title("BSI Test Plot")
plt.savefig("scratch/test.png", dpi=150)
print("PLOT CREATED SUCCESSFULLY")
