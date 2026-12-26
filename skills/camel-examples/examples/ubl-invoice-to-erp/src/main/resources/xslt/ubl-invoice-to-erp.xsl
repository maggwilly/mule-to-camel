<?xml version="1.0" encoding="UTF-8"?>
<xsl:stylesheet version="3.0"
    xmlns:xsl="http://www.w3.org/1999/XSL/Transform"
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:f="urn:camelx:templates:functions"
    xmlns:inv="urn:oasis:names:specification:ubl:schema:xsd:Invoice-2"
    xmlns:cac="urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2"
    xmlns:cbc="urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2"
    exclude-result-prefixes="#all">

  <xsl:output method="json" indent="no"/>

  <xsl:function name="f:party" as="map(*)">
    <xsl:param name="party" as="element(cac:Party)?"/>
    <xsl:sequence select="map {
      'name': string(($party/cac:PartyLegalEntity/cbc:RegistrationName, $party/cac:PartyName/cbc:Name)[1]),
      'vatId': string($party/cac:PartyTaxScheme[cac:TaxScheme/cbc:ID = 'VAT']/cbc:CompanyID),
      'endpoint': string($party/cbc:EndpointID),
      'country': string($party/cac:PostalAddress/cac:Country/cbc:IdentificationCode)
    }"/>
  </xsl:function>

  <xsl:template match="/inv:Invoice">
    <xsl:sequence select="map {
      'invoiceNumber': string(cbc:ID),
      'issueDate': string(cbc:IssueDate),
      'dueDate': string(cbc:DueDate),
      'typeCode': string(cbc:InvoiceTypeCode),
      'currency': string(cbc:DocumentCurrencyCode),
      'buyerReference': string(cbc:BuyerReference),
      'purchaseOrder': string(cac:OrderReference/cbc:ID),
      'supplier': f:party(cac:AccountingSupplierParty/cac:Party),
      'buyer': f:party(cac:AccountingCustomerParty/cac:Party),
      'paymentIban': string(cac:PaymentMeans/cac:PayeeFinancialAccount/cbc:ID),
      'lines': array {
        for $line in cac:InvoiceLine return map {
          'line': string($line/cbc:ID),
          'sku': string($line/cac:Item/cac:SellersItemIdentification/cbc:ID),
          'description': string($line/cac:Item/cbc:Name),
          'quantity': xs:decimal($line/cbc:InvoicedQuantity),
          'unit': string($line/cbc:InvoicedQuantity/@unitCode),
          'unitPrice': xs:decimal($line/cac:Price/cbc:PriceAmount),
          'netAmount': xs:decimal($line/cbc:LineExtensionAmount),
          'vatRate': xs:decimal(($line/cac:Item/cac:ClassifiedTaxCategory/cbc:Percent, 0)[1])
        }
      },
      'totals': map {
        'net': xs:decimal(cac:LegalMonetaryTotal/cbc:TaxExclusiveAmount),
        'vat': sum(cac:TaxTotal/cbc:TaxAmount[@currencyID = current()/cbc:DocumentCurrencyCode] ! xs:decimal(.)),
        'gross': xs:decimal(cac:LegalMonetaryTotal/cbc:TaxInclusiveAmount),
        'payable': xs:decimal(cac:LegalMonetaryTotal/cbc:PayableAmount)
      }
    }"/>
  </xsl:template>

</xsl:stylesheet>
