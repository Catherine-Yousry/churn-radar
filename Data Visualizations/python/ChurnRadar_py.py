import os
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

from matplotlib.path import Path
import matplotlib.patches as patches
import matplotlib.image as mpimg
from matplotlib.offsetbox import OffsetImage, AnnotationBbox

plt.style.use("seaborn-v0_8-whitegrid")


def draw_header(fig, title, subtitle, logo_path="ChurnRadar.png"):
    # el wavy background deh
    verts = [(0.0, 0.90),(0.25, 0.98),(0.65, 0.85),(1.0, 0.95),(1.0, 1.0),(0.0, 1.0),(0.0, 0.90)]
    codes = [Path.MOVETO,Path.CURVE4,Path.CURVE4,Path.CURVE4,Path.LINETO,Path.LINETO,Path.CLOSEPOLY]
    path = Path(verts, codes)
    patch1 = patches.PathPatch(path, facecolor="#1E3A8A", alpha=0.12, lw=0, transform=fig.transFigure)
    fig.patches.append(patch1)
    verts2 = [(0.0, 0.93),(0.35, 0.86),(0.75, 0.97),(1.0, 0.91),(1.0, 1.0),(0.0, 1.0),(0.0, 0.93),]
    path2 = Path(verts2, codes)
    patch2 = patches.PathPatch(path2, facecolor="#2563EB", alpha=0.18, lw=0, transform=fig.transFigure)
    fig.patches.append(patch2)
    
    # el logo
    img = mpimg.imread(logo_path)
    imagebox = OffsetImage(img, zoom=0.19)
    ab = AnnotationBbox(imagebox, (0.11, 0.902), frameon=False, xycoords="figure fraction")
    fig.add_artist(ab)

    # el title w el subtitle
    fig.text(0.14, 0.943, title, fontsize=22, fontweight="bold", color="#0F172A")
    fig.text(0.14, 0.920, subtitle, fontsize=11.5, color="#1E3A8A", fontweight="semibold")


class ClsChurn:
    def __init__(self, file_path):
        self.file_path = file_path

    def process_data(self):
        self.df = pd.read_csv(self.file_path)

        for col in self.df.select_dtypes(include=["object", "string"]).columns:
            self.df[col] = self.df[col].astype(str).str.strip()

        self.df["Churn"] = self.df["Churn"].replace({"1": "Yes", "0": "No", 1: "Yes", 0: "No"})
        self.df["Lost_Revenue"] = np.where(self.df["Churn"] == "Yes", self.df["MonthlyCharges"], 0)

        self.df["PaymentMethod"] = self.df["PaymentMethod"].replace(
            {
                "Bank transfer (automatic)": "Bank Transfer\n (Auto)",
                "Credit card (automatic)": "Credit Card\n (Auto)",
                "Electronic check": "Electronic\n Check",
                "Mailed check": "Mailed Check",
            })
        return self.df

    def get_kpis(self):
        total = self.df["customerID"].nunique()
        churned = (self.df["Churn"] == "Yes").sum()
        rate = (churned / total) * 100
        rev = self.df["Lost_Revenue"].sum()
        tenure = self.df["tenure"].mean()

        return {
            "Total Customers": total,
            "Churn Rate (%)": round(rate, 1),
            "Churned Customers": churned,
            "Lost Revenue ($)": round(rev, 0),
            "Avg Tenure (Months)": round(tenure, 1),
        }


# create dashboards
class ChurnDashboard:
    def __init__(self, df, kpis, output_dir="Data Visualizations\\python\\Dashboards"):
        self.df = df
        self.kpis = kpis
        self.output_dir = output_dir
        os.makedirs(output_dir, exist_ok=True)

    def format_axis(self, ax, title):
        ax.set_title(title,fontsize=12.5,fontweight="bold",color="#0F172A",pad=15,loc="center")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.spines["left"].set_color("#64748B")
        ax.spines["bottom"].set_color("#64748B")
        ax.grid(True, axis="x", alpha=0.35)
        ax.grid(True, axis="y", alpha=0.35)

    def dashboard_1(self):
        fig = plt.figure(figsize=(19, 12), facecolor="#CBD5E1")
        draw_header(fig,"  Churn Radar Performance","Executive Analytics & Telecom Attrition Risk Overview",logo_path="ChurnRadar.png")

        gs = fig.add_gridspec(3,2,height_ratios=[0.25, 1, 1],hspace=0.38,wspace=0.2,top=0.87,bottom=0.08,left=0.08,right=0.94)

        # KPI Cards
        kpi_ax = fig.add_subplot(gs[0, :])
        kpi_ax.axis("off")
        items = list(self.kpis.items())
        n = len(items)

        for i, (title, val) in enumerate(items):
            x = (i + 0.5) / n
            box_w = 0.16
            box_x = x - (box_w / 2)
            
            if "$" in title:
                text_val = f"${val:,.0f}"
            elif "(%)" in title:
                text_val = f"{val}%"
            else:
                text_val = f"{val:,}"
            
            rect = patches.Rectangle((box_x, 0.08), box_w, 0.82,facecolor="#FFFFFF", edgecolor="#38BDF8", linewidth=1.5)
            kpi_ax.add_patch(rect)
            kpi_ax.text(x,0.58,text_val,ha="center",va="center",fontsize=16,fontweight="bold",color="#1E3A8A")
            kpi_ax.text(x,0.22,title,ha="center",va="center",fontsize=10,fontweight="bold",color="#0F172A",alpha=0.75)

        # chart 1 lost revenue
        ax1 = fig.add_subplot(gs[1, 0])
        pay_df = (self.df.groupby("PaymentMethod")["Lost_Revenue"].sum().sort_values(ascending=True).reset_index())
        max_rev = pay_df["Lost_Revenue"].max()
        colors = []
        for v in pay_df["Lost_Revenue"]:
            if v == max_rev:
                colors.append("#2563EB")
            else:
                colors.append("#38BDF8")
        bars = ax1.barh(pay_df["PaymentMethod"], pay_df["Lost_Revenue"], color=colors, height=0.55)
        self.format_axis(ax1, "1. Lost Revenue by Payment Type")
        ax1.set_xlabel("Lost Revenue ($)", fontsize=10.5)
        ax1.tick_params(axis="y", labelsize=9.5)
        ax1.set_xlim(0, pay_df["Lost_Revenue"].max() * 1.05)

        # chart 2 tenure trend
        ax2 = fig.add_subplot(gs[1, 1])
        tenure_df = (self.df.groupby(["tenure", "Churn"]).size().unstack(fill_value=0).reset_index())
        if "Yes" in tenure_df.columns:
            ax2.plot(tenure_df["tenure"],tenure_df["Yes"],color="#2563EB",lw=2,marker="o",markersize=3,label="Churned")
            ax2.fill_between(tenure_df["tenure"], tenure_df["Yes"], color="#2563EB", alpha=0.08)

        if "No" in tenure_df.columns:
            ax2.plot(tenure_df["tenure"],tenure_df["No"],color="#1E3A8A",lw=2,marker="o",markersize=3,label="Retained")
            ax2.fill_between(tenure_df["tenure"], tenure_df["No"], color="#1E3A8A", alpha=0.08)

        self.format_axis(ax2, "2. Tenure vs. Attrition Trend")
        ax2.set_xlabel("Tenure (Months)", fontsize=10.5)
        ax2.legend(frameon=True, facecolor="#FFFFFF", fontsize=10.5, loc="upper right")

        # chart 3 donut chart
        ax3 = fig.add_subplot(gs[2, 0])
        churn_only = self.df[self.df["Churn"] == "Yes"]
        contract_counts = churn_only["Contract"].value_counts()
        total_churn = contract_counts.sum()
        labels = []
        for idx, val in contract_counts.items():
            pct = (val / total_churn) * 100
            labels.append(f"{idx}\n({pct:.1f}%)")

        ax3.pie(
            contract_counts,
            labels=labels,
            startangle=140,
            colors=["#1E3A8A", "#2563EB", "#38BDF8"],
            labeldistance=1.12,
            wedgeprops=dict(width=0.42, edgecolor="#CBD5E1", linewidth=2),
            textprops=dict(fontsize=8.5, fontweight="bold", color="#0F172A")
        )
        ax3.text(0, 0, f"Churned\n{total_churn:,.0f}", ha="center", va="center", fontsize=9, fontweight="bold", color="#0F172A")
        ax3.set_title("3. Churned Customers by Contract", fontsize=12.5, fontweight="bold", color="#0F172A", pad=12, loc="center")

        # chart 4 boxplot
        ax4 = fig.add_subplot(gs[2, 1])
        sns.boxplot(x="InternetService",y="MonthlyCharges",hue="Churn",data=self.df,palette={"No": "#38BDF8", "Yes": "#2563EB"},ax=ax4,width=0.55,fliersize=1.5)
        self.format_axis(ax4, "4. Avg. Monthly Charges by Churn")
        ax4.tick_params(axis="x", labelsize=10.5)
        ax4.legend(title="Churned", frameon=True, facecolor="#FFFFFF", fontsize=10.5)
        ax4.set_xlabel("Internet Service Type", fontsize=10.5)

        plt.savefig(r"Data Visualizations\python\Dashboards\Dashboard_1.png",dpi=300,bbox_inches="tight")
        plt.close()

    def dashboard_2(self):
        fig = plt.figure(figsize=(19, 12), facecolor="#CBD5E1")
        draw_header(fig,"    Churn Radar Deep-Dive","Behavioral Risk Factors, Security Adoption & Correlations",logo_path="ChurnRadar.png")

        gs = fig.add_gridspec(2, 2, hspace=0.38, wspace=0.2, top=0.8, bottom=0.08, left=0.08, right=0.94)

        # chart 5 correlation heatmap
        ax5 = fig.add_subplot(gs[0, 0])
        df_num = self.df.copy()
        df_num["Churned"] = (df_num["Churn"] == "Yes").astype(int)
        cols = ["tenure", "MonthlyCharges", "TotalCharges", "Lost_Revenue", "Churned"]
        sns.heatmap(df_num[cols].corr(),annot=True,cmap="Blues",center=0,fmt=".2f",linewidths=1,ax=ax5,cbar=True,annot_kws={"size": 10.5, "weight": "semibold"})
        self.format_axis(ax5, "5. Financial & Tenure Correlation Matrix")
        ax5.tick_params(axis="x", rotation=15, labelsize=10.5)
        ax5.tick_params(axis="y", rotation=0, labelsize=10.5)

        # chart 6 stacked bar
        ax6 = fig.add_subplot(gs[0, 1])
        sec_df = (self.df.groupby(["OnlineSecurity", "Churn"]).size().unstack(fill_value=0))
        sec_pct = sec_df.div(sec_df.sum(axis=1), axis=0) * 100
        sec_pct.plot(kind="bar", stacked=True, color=["#1E3A8A", "#2563EB"], ax=ax6, width=0.5)
        self.format_axis(ax6, "6. Online Security Impact on Churn Rate")
        ax6.set_xticklabels(sec_pct.index, rotation=0, fontsize=10.5)
        ax6.set_ylabel("Percentage (%)", fontsize=10.5)
        ax6.legend(["Retained", "Churned"], frameon=True, facecolor="#FFFFFF", fontsize=10.5)

        # chart 7 violin plot
        ax7 = fig.add_subplot(gs[1, 0])
        sns.violinplot(x="Contract",y="tenure",hue="Churn",data=self.df,split=True,palette={"No": "#38BDF8", "Yes": "#2563EB"},ax=ax7,inner="quart")
        self.format_axis(ax7, "7. Tenure Distribution by Contract")
        ax7.set_xlabel("Contract Type", fontsize=10.5)
        ax7.set_ylabel("Tenure (Months)", fontsize=10.5)
        ax7.legend(title="Churned", frameon=True, facecolor="#FFFFFF", fontsize=10.5)

        # chart 8 grouped bar
        ax8 = fig.add_subplot(gs[1, 1])
        tech_df = self.df.groupby(["TechSupport", "Churn"]).size().unstack(fill_value=0)
        tech_df.plot(kind="bar", color=["#1E3A8A", "#38BDF8"], ax=ax8, width=0.55)
        self.format_axis(ax8, "8. Customer Volume by Tech Support")
        ax8.set_xticklabels(tech_df.index, rotation=0, fontsize=10.5)
        ax8.set_xlabel("Tech Support", fontsize=10.5)
        ax8.set_ylabel("Customer Count", fontsize=10.5)
        ax8.legend(["Retained", "Churned"], frameon=True, facecolor="#FFFFFF", fontsize=10.5)

        plt.savefig(r"Data Visualizations\python\Dashboards\Dashboard_2.png",dpi=300,bbox_inches="tight")
        plt.close()


if __name__ == "__main__":
    file_path = r"EDA\Cleaned_Dataset.csv"

    obj = ClsChurn(file_path)
    clean_df = obj.process_data()
    kpis = obj.get_kpis()

    dashboard = ChurnDashboard(clean_df, kpis)
    dashboard.dashboard_1()
    dashboard.dashboard_2()
