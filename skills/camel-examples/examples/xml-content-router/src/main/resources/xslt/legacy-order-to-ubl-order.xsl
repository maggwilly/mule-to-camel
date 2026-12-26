<?xml version="1.0" encoding="UTF-8"?>
<xsl:stylesheet version="3.0"
    xmlns:xsl="http://www.w3.org/1999/XSL/Transform"
    xmlns:xs="http://www.w3.org/2001/XMLSchema"
    xmlns:legacy="urn:firefly:legacy:order:1"
    xmlns:f="urn:camelx:templates:functions"
    xmlns:map="http://www.w3.org/2005/xpath-functions/map"
    xmlns="urn:oasis:names:specification:ubl:schema:xsd:Order-2"
    xmlns:cac="urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2"
    xmlns:cbc="urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2"
    exclude-result-prefixes="xs legacy f map">

  <xsl:output method="xml" encoding="UTF-8" indent="yes"/>

  <xsl:variable name="units" select="map { 'PCE': 'C62', 'PC': 'C62', 'KG': 'KGM', 'L': 'LTR', 'M': 'MTR', 'H': 'HUR', 'BOX': 'BX' }"/>

  <xsl:function name="f:unit" as="xs:string">
    <xsl:param name="legacy" as="xs:string"/>
    <xsl:sequence select="if (map:contains($units, upper-case($legacy))) then $units(upper-case($legacy))
                          else error(xs:QName('f:unit'), 'unit ' || $legacy || ' has no UN/ECE code')"
/>
  </xsl:function>

  <xsl:template match="/legacy:PurchaseOrder">
    <Order>
      <cbc:UBLVersionID>2.1</cbc:UBLVersionID>
      <cbc:CustomizationID>urn:fdc:peppol.eu:poacc:trns:order:3</cbc:CustomizationID>
      <cbc:ProfileID>urn:fdc:peppol.eu:poacc:bis:order_only:3</cbc:ProfileID>
      <cbc:ID><xsl:value-of select="@number"/></cbc:ID>
      <cbc:IssueDate><xsl:value-of select="@date"/></cbc:IssueDate>
      <cbc:DocumentCurrencyCode><xsl:value-of select="legacy:Currency"/></cbc:DocumentCurrencyCode>
      <cac:BuyerCustomerParty>
        <cac:Party>
          <cbc:EndpointID schemeID="0088"><xsl:value-of select="legacy:Buyer/@gln"/></cbc:EndpointID>
          <cac:PartyName>
            <cbc:Name><xsl:value-of select="normalize-space(legacy:Buyer)"/></cbc:Name>
          </cac:PartyName>
        </cac:Party>
      </cac:BuyerCustomerParty>
      <cac:SellerSupplierParty>
        <cac:Party>
          <cbc:EndpointID schemeID="0088"><xsl:value-of select="legacy:Supplier/@gln"/></cbc:EndpointID>
          <cac:PartyName>
            <cbc:Name><xsl:value-of select="normalize-space(legacy:Supplier)"/></cbc:Name>
          </cac:PartyName>
        </cac:Party>
      </cac:SellerSupplierParty>
      <cac:AnticipatedMonetaryTotal>
        <cbc:LineExtensionAmount currencyID="{legacy:Currency}">
          <xsl:value-of select="format-number(sum(legacy:Line ! (xs:decimal(@qty) * xs:decimal(@price))), '0.00')"/>
        </cbc:LineExtensionAmount>
        <cbc:PayableAmount currencyID="{legacy:Currency}">
          <xsl:value-of select="format-number(sum(legacy:Line ! (xs:decimal(@qty) * xs:decimal(@price))), '0.00')"/>
        </cbc:PayableAmount>
      </cac:AnticipatedMonetaryTotal>
      <xsl:for-each select="legacy:Line">
        <cac:OrderLine>
          <cac:LineItem>
            <cbc:ID><xsl:value-of select="@no"/></cbc:ID>
            <cbc:Quantity unitCode="{f:unit(@unit)}"><xsl:value-of select="@qty"/></cbc:Quantity>
            <cbc:LineExtensionAmount currencyID="{../legacy:Currency}">
              <xsl:value-of select="format-number(xs:decimal(@qty) * xs:decimal(@price), '0.00')"/>
            </cbc:LineExtensionAmount>
            <cac:Price>
              <cbc:PriceAmount currencyID="{../legacy:Currency}"><xsl:value-of select="@price"/></cbc:PriceAmount>
            </cac:Price>
            <cac:Item>
              <cbc:Name><xsl:value-of select="normalize-space(.)"/></cbc:Name>
              <cac:SellersItemIdentification>
                <cbc:ID><xsl:value-of select="@article"/></cbc:ID>
              </cac:SellersItemIdentification>
            </cac:Item>
          </cac:LineItem>
        </cac:OrderLine>
      </xsl:for-each>
    </Order>
  </xsl:template>

</xsl:stylesheet>
