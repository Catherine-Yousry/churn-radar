using System;
using System.Data;
using System.Drawing;
using System.Windows.Forms;
using Microsoft.Data.SqlClient;

namespace ClubLookupApp
{
    public partial class Form1 : Form
    {
        private string connString = @"Server=localhost;Database=churnradardb;Trusted_Connection=True;TrustServerCertificate=True;";

        private TextBox txtId = null!;
        private ComboBox cmbGender = null!;
        private ComboBox cmbChurn = null!;
        private ComboBox cmbContractFilter = null!;
        private NumericUpDown numTenure = null!;
        private Button btnSearch = null!;
        private Button btnAdd = null!;
        private Button btnUpdate = null!;
        private Button btnDelete = null!;
        private Button btnClear = null!;
        private Button btnHighRisk = null!;
        private Button btnLoadAll = null!;
        private DataGridView dgvCustomers = null!;
        private Label lblStatus = null!;

        public Form1()
        {
            InitializeComponent();
            setup_ui();
            load_customers();
        }

        private void setup_ui()
        {
            this.Text = "churn radar — customer database manager";
            this.Size = new Size(980, 560);
            this.StartPosition = FormStartPosition.CenterScreen;
            this.BackColor = Color.FromArgb(15, 23, 42);
            this.ForeColor = Color.FromArgb(241, 245, 249);
            this.Font = new Font("Segoe UI", 9.5f);

            Panel pnlHeader = new Panel
            {
                Location = new Point(0, 0),
                Size = new Size(980, 58),
                BackColor = Color.FromArgb(30, 41, 59)
            };

            Label lblTitle = new Label
            {
                Text = "churn radar  |  sql server crud & analytics console",
                Font = new Font("Segoe UI", 12f, FontStyle.Bold),
                ForeColor = Color.FromArgb(56, 189, 248),
                Location = new Point(22, 16),
                AutoSize = true
            };
            pnlHeader.Controls.Add(lblTitle);

            Panel pnlForm = new Panel
            {
                Location = new Point(20, 75),
                Size = new Size(320, 415),
                BackColor = Color.FromArgb(30, 41, 59)
            };

            Label lblSection = new Label
            {
                Text = "customer record editor",
                Font = new Font("Segoe UI", 10f, FontStyle.Bold),
                ForeColor = Color.FromArgb(148, 163, 184),
                Location = new Point(18, 15),
                AutoSize = true
            };

            Label lblId = new Label { Text = "customer id:", Location = new Point(18, 52), AutoSize = true };
            txtId = new TextBox
            {
                Location = new Point(18, 75),
                Width = 195,
                BackColor = Color.FromArgb(15, 23, 42),
                ForeColor = Color.White,
                BorderStyle = BorderStyle.FixedSingle
            };

            btnSearch = create_button("search", new Point(222, 73), new Size(80, 27), Color.FromArgb(2, 132, 199));

            Label lblGender = new Label { Text = "gender:", Location = new Point(18, 115), AutoSize = true };
            cmbGender = new ComboBox
            {
                Location = new Point(18, 138),
                Width = 284,
                DropDownStyle = ComboBoxStyle.DropDownList,
                BackColor = Color.FromArgb(15, 23, 42),
                ForeColor = Color.White,
                FlatStyle = FlatStyle.Flat
            };
            cmbGender.Items.AddRange(new object[] { "Female", "Male" });
            cmbGender.SelectedIndex = 0;

            Label lblTenure = new Label { Text = "tenure (months):", Location = new Point(18, 180), AutoSize = true };
            numTenure = new NumericUpDown
            {
                Location = new Point(18, 203),
                Width = 284,
                Minimum = 0,
                Maximum = 120,
                Value = 1,
                BackColor = Color.FromArgb(15, 23, 42),
                ForeColor = Color.White,
                BorderStyle = BorderStyle.FixedSingle
            };

            Label lblChurn = new Label { Text = "churn status:", Location = new Point(18, 245), AutoSize = true };
            cmbChurn = new ComboBox
            {
                Location = new Point(18, 268),
                Width = 284,
                DropDownStyle = ComboBoxStyle.DropDownList,
                BackColor = Color.FromArgb(15, 23, 42),
                ForeColor = Color.White,
                FlatStyle = FlatStyle.Flat
            };
            cmbChurn.Items.AddRange(new object[] { "No", "Yes" });
            cmbChurn.SelectedIndex = 0;

            btnAdd = create_button("add", new Point(18, 320), new Size(90, 34), Color.FromArgb(16, 185, 129));
            btnUpdate = create_button("update", new Point(115, 320), new Size(90, 34), Color.FromArgb(245, 158, 11));
            btnDelete = create_button("delete", new Point(212, 320), new Size(90, 34), Color.FromArgb(239, 68, 68));
            btnClear = create_button("clear fields", new Point(18, 364), new Size(284, 32), Color.FromArgb(71, 85, 105));

            pnlForm.Controls.AddRange(new Control[] {
                lblSection, lblId, txtId, btnSearch,
                lblGender, cmbGender, lblTenure, numTenure,
                lblChurn, cmbChurn, btnAdd, btnUpdate, btnDelete, btnClear
            });

            Panel pnlGrid = new Panel
            {
                Location = new Point(358, 75),
                Size = new Size(585, 415),
                BackColor = Color.FromArgb(30, 41, 59)
            };

            btnLoadAll = create_button("all customers (top 100)", new Point(15, 14), new Size(182, 32), Color.FromArgb(51, 65, 85));
            btnHighRisk = create_button("high-risk view", new Point(204, 14), new Size(132, 32), Color.FromArgb(147, 51, 234));

            cmbContractFilter = new ComboBox
            {
                Location = new Point(343, 17),
                Width = 227,
                DropDownStyle = ComboBoxStyle.DropDownList,
                BackColor = Color.FromArgb(15, 23, 42),
                ForeColor = Color.White,
                FlatStyle = FlatStyle.Flat
            };
            cmbContractFilter.Items.AddRange(new object[] {
                "filter by contract...",
                "Month-to-month",
                "One year",
                "Two year"
            });
            cmbContractFilter.SelectedIndex = 0;

            dgvCustomers = new DataGridView
            {
                Location = new Point(15, 58),
                Size = new Size(555, 342),
                BackgroundColor = Color.FromArgb(15, 23, 42),
                BorderStyle = BorderStyle.None,
                AutoSizeColumnsMode = DataGridViewAutoSizeColumnsMode.Fill,
                SelectionMode = DataGridViewSelectionMode.FullRowSelect,
                MultiSelect = false,
                ReadOnly = true,
                AllowUserToAddRows = false,
                RowHeadersVisible = false,
                EnableHeadersVisualStyles = false,
                GridColor = Color.FromArgb(51, 65, 85)
            };

            dgvCustomers.ColumnHeadersDefaultCellStyle.BackColor = Color.FromArgb(30, 41, 59);
            dgvCustomers.ColumnHeadersDefaultCellStyle.ForeColor = Color.FromArgb(56, 189, 248);
            dgvCustomers.ColumnHeadersDefaultCellStyle.Font = new Font("Segoe UI", 9.5f, FontStyle.Bold);
            dgvCustomers.ColumnHeadersHeight = 34;

            dgvCustomers.DefaultCellStyle.BackColor = Color.FromArgb(15, 23, 42);
            dgvCustomers.DefaultCellStyle.ForeColor = Color.FromArgb(226, 232, 240);
            dgvCustomers.DefaultCellStyle.SelectionBackColor = Color.FromArgb(2, 132, 199);
            dgvCustomers.DefaultCellStyle.SelectionForeColor = Color.White;
            dgvCustomers.RowTemplate.Height = 28;

            pnlGrid.Controls.AddRange(new Control[] { btnLoadAll, btnHighRisk, cmbContractFilter, dgvCustomers });

            lblStatus = new Label
            {
                Text = "ready  |  connected to churnradardb",
                Location = new Point(22, 498),
                AutoSize = true,
                ForeColor = Color.FromArgb(148, 163, 184)
            };

            btnSearch.Click += btn_search_click;
            btnAdd.Click += btn_add_click;
            btnUpdate.Click += btn_update_click;
            btnDelete.Click += btn_delete_click;
            btnClear.Click += (s, e) => clear_inputs();
            btnLoadAll.Click += (s, e) => load_customers();
            btnHighRisk.Click += btn_high_risk_click;
            cmbContractFilter.SelectedIndexChanged += cmb_contract_changed;
            dgvCustomers.CellClick += dgv_customers_cell_click;

            this.Controls.AddRange(new Control[] { pnlHeader, pnlForm, pnlGrid, lblStatus });
        }

        private Button create_button(string text, Point location, Size size, Color bg)
        {
            Button btn = new Button
            {
                Text = text,
                Location = location,
                Size = size,
                BackColor = bg,
                ForeColor = Color.White,
                FlatStyle = FlatStyle.Flat,
                Font = new Font("Segoe UI", 9f, FontStyle.Bold),
                Cursor = Cursors.Hand
            };
            btn.FlatAppearance.BorderSize = 0;
            return btn;
        }

        private void load_customers()
        {
            try
            {
                using (SqlConnection conn = new SqlConnection(connString))
                {
                    string query = @"
                        select top 100 c.customerid, c.gender, b.tenure, b.churn 
                        from customer c 
                        join billing b on c.customerid = b.customerid";
                    SqlDataAdapter adapter = new SqlDataAdapter(query, conn);
                    DataTable dt = new DataTable();
                    adapter.Fill(dt);
                    dgvCustomers.DataSource = dt;
                    lblStatus.Text = $"loaded {dt.Rows.Count} customer records from churnradardb.";
                }
            }
            catch (Exception ex)
            {
                lblStatus.Text = "error loading table: " + ex.Message;
            }
        }

        private void dgv_customers_cell_click(object? sender, DataGridViewCellEventArgs e)
        {
            if (e.RowIndex < 0) return;

            DataGridViewRow row = dgvCustomers.Rows[e.RowIndex];
            if (dgvCustomers.Columns.Contains("customerid") && row.Cells["customerid"].Value != null)
                txtId.Text = row.Cells["customerid"].Value.ToString() ?? "";

            if (dgvCustomers.Columns.Contains("gender") && row.Cells["gender"].Value != null)
                cmbGender.SelectedItem = row.Cells["gender"].Value.ToString();

            if (dgvCustomers.Columns.Contains("tenure") && int.TryParse(row.Cells["tenure"].Value?.ToString(), out int t))
                numTenure.Value = Math.Clamp(t, 0, 120);

            if (dgvCustomers.Columns.Contains("churn") && row.Cells["churn"].Value != null)
                cmbChurn.SelectedItem = row.Cells["churn"].Value.ToString();
        }

        private void btn_search_click(object? sender, EventArgs e)
        {
            string id = txtId.Text.Trim();
            if (string.IsNullOrEmpty(id))
            {
                MessageBox.Show("enter a customer id first.");
                return;
            }

            try
            {
                using (SqlConnection conn = new SqlConnection(connString))
                {
                    conn.Open();
                    string query = @"
                        select c.customerid, c.gender, b.tenure, b.churn 
                        from customer c 
                        join billing b on c.customerid = b.customerid 
                        where c.customerid = @id";

                    using (SqlCommand cmd = new SqlCommand(query, conn))
                    {
                        cmd.Parameters.AddWithValue("@id", id);
                        SqlDataAdapter adapter = new SqlDataAdapter(cmd);
                        DataTable dt = new DataTable();
                        adapter.Fill(dt);

                        if (dt.Rows.Count > 0)
                        {
                            DataRow row = dt.Rows[0];
                            cmbGender.SelectedItem = row["gender"]?.ToString();
                            numTenure.Value = Math.Clamp(Convert.ToInt32(row["tenure"]), 0, 120);
                            cmbChurn.SelectedItem = row["churn"]?.ToString();
                            dgvCustomers.DataSource = dt;
                            lblStatus.Text = $"found record for {id}.";
                        }
                        else
                        {
                            MessageBox.Show("id not found.");
                        }
                    }
                }
            }
            catch (Exception ex)
            {
                MessageBox.Show("error: " + ex.Message);
            }
        }

        private void btn_add_click(object? sender, EventArgs e)
        {
            string id = txtId.Text.Trim();
            if (string.IsNullOrEmpty(id))
            {
                MessageBox.Show("enter a customer id.");
                return;
            }

            try
            {
                using (SqlConnection conn = new SqlConnection(connString))
                {
                    conn.Open();

                    string queryCustomer = "insert into customer (customerid, gender) values (@id, @gender)";
                    using (SqlCommand cmd1 = new SqlCommand(queryCustomer, conn))
                    {
                        cmd1.Parameters.AddWithValue("@id", id);
                        cmd1.Parameters.AddWithValue("@gender", cmbGender.SelectedItem?.ToString() ?? "Female");
                        cmd1.ExecuteNonQuery();
                    }

                    string queryBilling = "insert into billing (customerid, tenure, churn) values (@id, @tenure, @churn)";
                    using (SqlCommand cmd2 = new SqlCommand(queryBilling, conn))
                    {
                        cmd2.Parameters.AddWithValue("@id", id);
                        cmd2.Parameters.AddWithValue("@tenure", (int)numTenure.Value);
                        cmd2.Parameters.AddWithValue("@churn", cmbChurn.SelectedItem?.ToString() ?? "No");
                        cmd2.ExecuteNonQuery();
                    }

                    load_customers();
                    lblStatus.Text = $"added customer {id}.";
                    MessageBox.Show("customer added.");
                }
            }
            catch (Exception ex)
            {
                MessageBox.Show("error: " + ex.Message);
            }
        }

        private void btn_update_click(object? sender, EventArgs e)
        {
            string id = txtId.Text.Trim();
            if (string.IsNullOrEmpty(id))
            {
                MessageBox.Show("enter a customer id.");
                return;
            }

            try
            {
                using (SqlConnection conn = new SqlConnection(connString))
                {
                    conn.Open();

                    string queryCustomer = "update customer set gender = @gender where customerid = @id";
                    int rows1;
                    using (SqlCommand cmd1 = new SqlCommand(queryCustomer, conn))
                    {
                        cmd1.Parameters.AddWithValue("@id", id);
                        cmd1.Parameters.AddWithValue("@gender", cmbGender.SelectedItem?.ToString() ?? "Female");
                        rows1 = cmd1.ExecuteNonQuery();
                    }

                    string queryBilling = "update billing set tenure = @tenure, churn = @churn where customerid = @id";
                    using (SqlCommand cmd2 = new SqlCommand(queryBilling, conn))
                    {
                        cmd2.Parameters.AddWithValue("@id", id);
                        cmd2.Parameters.AddWithValue("@tenure", (int)numTenure.Value);
                        cmd2.Parameters.AddWithValue("@churn", cmbChurn.SelectedItem?.ToString() ?? "No");
                        cmd2.ExecuteNonQuery();
                    }

                    load_customers();
                    lblStatus.Text = rows1 > 0 ? $"updated customer {id}." : "id not found.";
                    MessageBox.Show(rows1 > 0 ? "customer updated." : "id not found.");
                }
            }
            catch (Exception ex)
            {
                MessageBox.Show("error: " + ex.Message);
            }
        }

        private void btn_delete_click(object? sender, EventArgs e)
        {
            string id = txtId.Text.Trim();
            if (string.IsNullOrEmpty(id))
            {
                MessageBox.Show("enter a customer id.");
                return;
            }

            try
            {
                using (SqlConnection conn = new SqlConnection(connString))
                {
                    conn.Open();
                    string query = "delete from customer where customerid = @id";
                    using (SqlCommand cmd = new SqlCommand(query, conn))
                    {
                        cmd.Parameters.AddWithValue("@id", id);
                        int rows = cmd.ExecuteNonQuery();
                        if (rows > 0)
                        {
                            clear_inputs();
                            load_customers();
                            lblStatus.Text = $"deleted customer {id}.";
                            MessageBox.Show("customer deleted.");
                        }
                        else
                        {
                            MessageBox.Show("id not found.");
                        }
                    }
                }
            }
            catch (Exception ex)
            {
                MessageBox.Show("error: " + ex.Message);
            }
        }

        private void btn_high_risk_click(object? sender, EventArgs e)
        {
            try
            {
                using (SqlConnection conn = new SqlConnection(connString))
                {
                    string query = "select top 100 * from vw_high_risk_active_customers";
                    SqlDataAdapter adapter = new SqlDataAdapter(query, conn);
                    DataTable dt = new DataTable();
                    adapter.Fill(dt);
                    dgvCustomers.DataSource = dt;
                    lblStatus.Text = $"loaded {dt.Rows.Count} rows from view: vw_high_risk_active_customers.";
                }
            }
            catch (Exception ex)
            {
                MessageBox.Show("view error: " + ex.Message);
            }
        }

        private void cmb_contract_changed(object? sender, EventArgs e)
        {
            if (cmbContractFilter.SelectedIndex <= 0) return;

            string contract = cmbContractFilter.SelectedItem?.ToString() ?? "";
            try
            {
                using (SqlConnection conn = new SqlConnection(connString))
                {
                    SqlCommand cmd = new SqlCommand("sp_get_churn_by_contract", conn);
                    cmd.CommandType = CommandType.StoredProcedure;
                    cmd.Parameters.AddWithValue("@contract_type", contract);

                    SqlDataAdapter adapter = new SqlDataAdapter(cmd);
                    DataTable dt = new DataTable();
                    adapter.Fill(dt);
                    dgvCustomers.DataSource = dt;
                    lblStatus.Text = $"executed stored procedure sp_get_churn_by_contract ('{contract}').";
                }
            }
            catch (Exception ex)
            {
                MessageBox.Show("stored procedure error: " + ex.Message);
            }
        }

        private void clear_inputs()
        {
            txtId.Clear();
            cmbGender.SelectedIndex = 0;
            numTenure.Value = 1;
            cmbChurn.SelectedIndex = 0;
            lblStatus.Text = "fields cleared.";
        }
    }
}
