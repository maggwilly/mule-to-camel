<?xml version="1.0" encoding="UTF-8"?>
<!-- xj ignores namespaces and does not keep attributes under a known name: this sheet gives plain elements, then xj makes the JSON. -->
<xsl:stylesheet version="3.0" xmlns:xsl="http://www.w3.org/1999/XSL/Transform" xmlns:o="urn:orders" exclude-result-prefixes="o">
  <xsl:template match="/o:order">
    <order>
      <id><xsl:value-of select="@id"/></id>
      <xsl:copy-of select="customer, total" copy-namespaces="no"/>
      <xsl:for-each select="lines/line"><line><sku><xsl:value-of select="@sku"/></sku><xsl:copy-of select="qty, note" copy-namespaces="no"/></line></xsl:for-each>
    </order>
  </xsl:template>
</xsl:stylesheet>
