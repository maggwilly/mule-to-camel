<xsl:stylesheet version="3.0"
    xmlns:xsl="http://www.w3.org/1999/XSL/Transform"
    xmlns:cus="urn:example:legacy:customer"
    exclude-result-prefixes="#all">
  <xsl:output method="json" indent="no"/>
  <xsl:template match="/">
    <xsl:variable name="customer" select="(//cus:customer)[1]"/>
    <xsl:sequence select="map {
      'customerId': string($customer/cus:id),
      'name': string($customer/cus:name),
      'segment': lower-case(replace(string($customer/cus:segment), '_', '-')),
      'creditLimit': map {
        'amount': number($customer/cus:creditLimit),
        'currency': string($customer/cus:creditLimit/@currency)
      },
      'active': string($customer/cus:status) = 'ACTIVE',
      'customerSince': string($customer/cus:createdOn)
    }"/>
  </xsl:template>
</xsl:stylesheet>
