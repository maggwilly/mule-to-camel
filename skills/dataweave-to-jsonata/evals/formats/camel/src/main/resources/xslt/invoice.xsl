<?xml version="1.0" encoding="UTF-8"?>
<xsl:stylesheet version="3.0" xmlns:xsl="http://www.w3.org/1999/XSL/Transform" xmlns:xs="http://www.w3.org/2001/XMLSchema" exclude-result-prefixes="xs">
  <xsl:template match="/doc">
    <invoice>
      <number><xsl:value-of select="@num"/></number>
      <xsl:for-each select="item"><row><code><xsl:value-of select="code"/></code><amount><xsl:value-of select="xs:decimal(qty) * xs:decimal(price)"/></amount></row></xsl:for-each>
    </invoice>
  </xsl:template>
</xsl:stylesheet>
