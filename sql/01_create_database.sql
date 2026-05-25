-- Run against master database to create InvoiceDB
IF NOT EXISTS (SELECT name FROM sys.databases WHERE name = N'InvoiceDB')
BEGIN
    CREATE DATABASE InvoiceDB;
END
GO

USE InvoiceDB;
GO
