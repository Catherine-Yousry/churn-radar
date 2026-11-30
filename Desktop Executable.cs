using System;
using Microsoft.Data.SqlClient;
string connString= @"Server=localhost;Database= churnradardb; Trusted_Connection= True;TrustServerCertificate=True;";
Console.Write("enter customer id:");
string id = Console.ReadLine()?.Trim() ?? "" ;
try
{
    using (SqlConnection conn = new SqlConnection(connString))
    {
        conn.Open();
        string query = "select gender,tenure, churn from customer where customerid= @id";
        using (SqlCommand cmd = new SqlCommand(query, conn))
        {
            cmd.Parameters.AddWithValue("@id", id);
        }
    }
}
