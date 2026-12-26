<?xml version="1.0" encoding="UTF-8"?>
<!-- Input: the XML form of the JSON written by xj, <object><field xj:name="id">…. -->
<xsl:stylesheet version="3.0" xmlns:xsl="http://www.w3.org/1999/XSL/Transform" xmlns:xj="http://camel.apache.org/component/xj" xmlns:o="urn:orders" exclude-result-prefixes="xj">
  <xsl:output method="xml" encoding="UTF-8"/>
  <xsl:template match="/">
    <o:order id="{*/*[@xj:name='id']}">
      <customer><xsl:value-of select="*/*[@xj:name='customer']"/></customer>
      <lines>
        <xsl:for-each select="*/*[@xj:name='lines']/*">
          <line sku="{*[@xj:name='sku']}">
            <qty><xsl:value-of select="*[@xj:name='qty']"/></qty>
            <xsl:if test="*[@xj:name='note'][not(@xj:type='null')]"><note><xsl:value-of select="*[@xj:name='note']"/></note></xsl:if>
          </line>
        </xsl:for-each>
      </lines>
    </o:order>
  </xsl:template>
</xsl:stylesheet>
