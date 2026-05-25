USE InvoiceDB;
GO

CREATE OR ALTER PROCEDURE dbo.usp_GetDailyProcessedInvoices
    @ExportDate DATE = NULL
AS
BEGIN
    SET NOCOUNT ON;

    IF @ExportDate IS NULL
        SET @ExportDate = CAST(GETUTCDATE() AS DATE);

    SELECT
        id,
        invoice_number,
        invoice_date,
        vendor_name,
        total_amount,
        currency,
        filename,
        status,
        processed_at,
        created_at
    FROM dbo.invoices
    WHERE status = 'processed'
      AND processed_at IS NOT NULL
      AND CAST(processed_at AS DATE) = @ExportDate
    ORDER BY processed_at ASC;
END
GO
