USE InvoiceDB;
GO

IF OBJECT_ID(N'dbo.invoices', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.invoices (
        id              INT IDENTITY(1,1) PRIMARY KEY,
        invoice_number  NVARCHAR(100) NULL,
        invoice_date    NVARCHAR(50) NULL,
        vendor_name     NVARCHAR(255) NULL,
        total_amount    DECIMAL(18,2) NULL,
        currency        NVARCHAR(10) NULL,
        filename        NVARCHAR(500) NOT NULL,
        status          NVARCHAR(20) NOT NULL DEFAULT 'pending',
        error_message   NVARCHAR(MAX) NULL,
        processed_at    DATETIMEOFFSET NULL,
        created_at      DATETIMEOFFSET NOT NULL DEFAULT SYSDATETIMEOFFSET()
    );

    CREATE INDEX IX_invoices_status ON dbo.invoices(status);
    CREATE INDEX IX_invoices_invoice_number ON dbo.invoices(invoice_number);
    CREATE INDEX IX_invoices_processed_at ON dbo.invoices(processed_at);
END
GO
